#!/usr/bin/env python3
"""branch_cov.py — which branches of src/ the suites never take (rekha 1.2.4).

    python3 scripts/branch_cov.py [--jobs N] [--list] [suite.cyr ...]    # default: every programs/*_test.cyr

`cyrius coverage --exec` counts the FUNCTIONS a run enters, and has read all of them since 1.1.2: it can no
longer say what is untested. This marks every arm — each function, loop and `if` body, each `else`, and the
missing `else` of an `if` that has none — in private copies of the tree, builds and runs the suites there, and
counts the arms any of them reached. Nothing in this checkout changes.

    src/cff.cyr   851 of 902
    ...
    src/cff.cyr:656   if taken       if (fdselect + 3 > end) { return 0; }

`--list` prints the arms not reached, as above; they are written to build/branch-cov.txt either way. A suite
that does not build or pass is named, and the exit status is 1: its arms may be missing from the count.

⚠ An arm that ran is not an arm that is CHECKED: a suite can walk through a branch and assert nothing about
it. And `a || b` is one condition here, whichever half held.
⚠ x86_64 Linux: the marks are bytes in a mapped file, reached by raw system calls.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from queue import Queue

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = re.compile(r'#[^\n]*|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|[A-Za-z_]\w*|[(){}]')
# The marks are a file mapped at a fixed address (MAP_SHARED | MAP_FIXED_NOREPLACE) by a top-level initializer,
# which runs before `main`: an arm costs one store, and hostile_test takes half the time it did when it was a call.
AT = 0x200000000000
RUNTIME = """
var rekha_cov_at = syscall(9, %d, %d, 3, 0x100001, syscall(2, "%s", 2, 0), 0);
"""


def mark(text, name, arms):
    """`text` with a store in every arm; appends (file, line, kind) to `arms`, whose index is the byte stored to."""
    out, last, stack, parens, kind, at = [], 0, [], 0, None, 0
    toks = [m for m in TOKEN.finditer(text) if m.group()[0] not in "#\"'"]

    def arm(what, pos):
        arms.append((name, text.count("\n", 0, pos) + 1, what))
        return "store8(%d, 1);" % (AT + len(arms) - 1)

    for i, m in enumerate(toks):
        t = m.group()
        if t in ("if", "elif", "while", "else", "fn", "enum", "struct"):
            kind, at = t, m.start()
        elif t == "(":
            parens += 1
        elif t == ")":
            parens -= 1
        elif t == "{":
            assert parens == 0, (name, text.count("\n", 0, m.start()) + 1)
            stack.append((kind, at))
            if kind not in ("enum", "struct", None):  # None: a bare block, which is no branch
                what = {"if": "if taken", "elif": "elif taken", "while": "loop body", "else": "else", "fn": "function"}[kind]
                out += [text[last:m.end()], " ", arm(what, at)]
                last = m.end()
            kind = None
        elif t == "}":
            was, opened = stack.pop()
            if was in ("if", "elif") and not (i + 1 < len(toks) and toks[i + 1].group() in ("else", "elif")):
                out += [text[last:m.end()], " else { ", arm(was + " not taken", opened), " }"]
                last = m.end()
    assert not stack and parens == 0, name
    return "".join(out) + text[last:]


def main():
    ap = argparse.ArgumentParser(usage="branch_cov.py [--jobs N] [--list] [suite.cyr ...]")
    ap.add_argument("--jobs", type=int, default=min(6, os.cpu_count() or 1))
    ap.add_argument("--list", action="store_true")
    ap.add_argument("suites", nargs="*")
    a = ap.parse_args()
    suites = [os.path.basename(s) for s in a.suites or sorted(glob.glob(REPO + "/programs/*_test.cyr"))]
    arms, marked = [], {}
    for p in sorted(glob.glob(REPO + "/src/*.cyr")):
        marked[os.path.basename(p)] = mark(open(p, encoding="utf-8").read(), "src/" + os.path.basename(p), arms)
    os.makedirs(REPO + "/build", exist_ok=True)
    failed, hit = [], bytearray(len(arms))
    # the slowest suites first, by the last run's times, so that none of them starts when the rest are done
    try:
        took = json.load(open(REPO + "/build/branch-cov.times"))
    except (OSError, ValueError):
        took = {"mutate_test.cyr": 2, "hint_ops_test.cyr": 1, "cut_test.cyr": 1}
    suites.sort(key=lambda s: -took.get(s, 0))
    with tempfile.TemporaryDirectory(prefix="branch-cov.", dir=REPO + "/build") as work:
        free = Queue()
        for j in range(max(1, min(a.jobs, len(suites)))):
            tree = "%s/%d" % (work, j)
            shutil.copytree(REPO, tree, ignore=lambda d, n: {".git", "build", ".claude"} & set(n) if d == REPO else ())
            os.mkdir(tree + "/build")
            for f, s in marked.items():
                if f == "error.cyr":  # the first file every program includes
                    s += RUNTIME % (AT, len(arms), tree + "/build/arms")
                open("%s/src/%s" % (tree, f), "w", encoding="utf-8").write(s)
            open(tree + "/build/arms", "wb").write(bytes(len(arms)))
            free.put(tree)

        def one(suite):
            tree, t0 = free.get(), time.monotonic()
            try:
                for cmd in (["cyrius", "build", "programs/" + suite, "build/t"], ["./build/t"]):
                    r = subprocess.run(cmd, cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    if r.returncode:
                        failed.append(suite)
                        print("FAIL %s: %s exited %d\n%s" % (suite, cmd[0], r.returncode,
                                                             r.stdout.decode("utf-8", "replace")[-600:]))
                        return
            finally:
                took[suite] = time.monotonic() - t0
                free.put(tree)

        with ThreadPoolExecutor(free.qsize()) as ex:
            list(ex.map(one, suites))
        for _ in range(free.qsize()):
            for i, b in enumerate(open(free.get() + "/build/arms", "rb").read()):
                hit[i] |= b
    json.dump(took, open(REPO + "/build/branch-cov.times", "w"))
    lines = {f: open(REPO + "/" + f, encoding="utf-8").read().split("\n") for f in {x[0] for x in arms}}
    missed = ["%s:%d\t%s\t%s" % (f, n, k, lines[f][n - 1].strip()) for (f, n, k), h in zip(arms, hit) if not h]
    open(REPO + "/build/branch-cov.txt", "w", encoding="utf-8").write("".join(x + "\n" for x in missed))
    if a.list:
        print("\n".join(missed))
    for f in sorted(lines):
        got = [h for x, h in zip(arms, hit) if x[0] == f]
        print("%-16s %5d of %d" % (f, sum(got), len(got)))
    print("branch_cov: %d of %d arms, %.1f%%, over %d suites, %d failed"
          % (sum(hit), len(arms), 100.0 * sum(hit) / len(arms), len(suites), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

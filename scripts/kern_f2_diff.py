#!/usr/bin/env python3
"""kern_f2_diff.py — `kern` format 2, the class-based table, against HarfBuzz (rekha 1.2.5).

    python3 scripts/kern_f2_diff.py              # fonts built here; needs uharfbuzz
    python3 scripts/kern_f2_diff.py <directory>  # the fonts there that carry one, instead

⛔ HARFBUZZ IS THE ONLY REFERENCE. FreeType 2.14.3 (ttkern.c) and fontTools read no format 2.

  sound     random fonts in Microsoft's form and Apple's: one to three subtables of formats 2 and 0, the class
            tables and the array in any order, gaps between them. What each was built to say, what HarfBuzz
            shapes and what rekha answers must be one number for every pair asked.
  broken    one subtable with one or two fields changed, and some cut short. ⚠ rekha is the stricter here
            (src/kern.cyr's header has the rules), so its answer must be HarfBuzz's number or 0. Which of the
            two is held to value(), below, which has the rules of each a second time: it catches a slip in
            the code, not a rule both have wrong. The pairs HarfBuzz answers and rekha does not are counted
            under the rule that refused them.
  <directory>  every glyph with every glyph of each font there that has such a subtable, against HarfBuzz.

HarfBuzz is asked by shaping: a font with no GPOS kerns from this table, and the two advances of a pair move
by its value. ⚠ It reads no OVERRIDE and no MINIMUM bit; programs/kern_test.cyr holds rekha to those.
⛔ Builds a throwaway Cyrius program under build/ (gitignored). Run from the repo root.
"""
import collections
import glob
import os
import random
import struct
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "build")
SOUND, BROKEN, NG = 800, 2400, 60
CHARS = 0x100000                       # glyph g is character CHARS + g, in a private-use plane
APART = 5000                           # a glyph no class table built here reaches, to keep pairs apart

# Reads "build/_kern_f2_job": per font its length and bytes, then a count of pairs and each as u32 l, r, all
# little-endian. Writes the adjustment of each pair as i32.
DUMPER = r'''include "programs/prelude.cyr"

fn main(): i64 {
    alloc_init();
    var cap = 134217728;
    var buf = alloc(cap);
    var out = alloc(cap);
    var n = file_read_all("build/_kern_f2_job", buf, cap);
    var p = 0;
    var at = 0;
    while (p < n) {
        var len = load32(buf + p) & 0xFFFFFFFF;
        var f = rekha_font_open(buf + p + 4, len);
        p = p + 4 + len;
        var k = load32(buf + p) & 0xFFFFFFFF;
        p = p + 4;
        while (k > 0) {
            var l = load32(buf + p) & 0xFFFFFFFF;
            var r = load32(buf + p + 4) & 0xFFFFFFFF;
            store32(out + at, rekha_kern_table_pair(f, l, r));
            at = at + 4;
            p = p + 8;
            k = k - 1;
        }
    }
    file_write_all("build/_kern_f2_out", out, at);
    return 0;
}

var exit_code = main();
syscall(60, exit_code);
'''


# ---------------------------------------------------------------- fonts

def face(ng, kern):
    head, hhea = bytearray(54), bytearray(36)
    struct.pack_into(">I", head, 0, 0x10000)
    struct.pack_into(">H", head, 18, 1000)
    struct.pack_into(">I", hhea, 0, 0x10000)
    struct.pack_into(">H", hhea, 34, 1)
    cmap = struct.pack(">HHHHI", 0, 1, 3, 10, 12) \
        + struct.pack(">HHIIIIII", 12, 0, 28, 0, 1, CHARS + 1, CHARS + 65534, 1)
    tables = {"cmap": cmap, "glyf": bytes(4), "head": bytes(head), "hhea": bytes(hhea),
              "hmtx": struct.pack(">Hh", 500, 0) + bytes(2 * (ng - 1)), "kern": kern,
              "loca": bytes(2 * (ng + 1)), "maxp": struct.pack(">IH", 0x10000, ng) + bytes(26)}
    at = 12 + 16 * len(tables)
    entries, body = b"", b""
    for tag, data in sorted(tables.items()):
        entries += struct.pack(">4sIII", tag.encode(), 0, at + len(body), len(data))
        body += data + bytes(-len(data) % 4)
    return struct.pack(">IHHHH", 0x10000, len(tables), 0, 0, 0) + entries + body


def table(apple, subs):
    """`subs`: (format, body) of each subtable, its body from behind the header."""
    out = struct.pack(">II", 0x10000, len(subs)) if apple else struct.pack(">HH", 0, len(subs))
    for fmt, body in subs:
        out += struct.pack(">IBBH", 8 + len(body), 0, fmt, 0) if apple \
            else struct.pack(">HHBB", 0, 6 + len(body), fmt, 1)
        out += body
    return out


def format0(rng):
    pairs = {(rng.randrange(NG), rng.randrange(NG)): rng.randrange(-900, 900)
             for _ in range(rng.randrange(40))}
    body = struct.pack(">HHHH", len(pairs), 0, 0, 0)
    return body + b"".join(struct.pack(">HHh", *k, v) for k, v in sorted(pairs.items())), pairs


def format2(rng, hdr):
    """A subtable's body and what it says: rows and columns of 0 for the glyphs that do not kern."""
    rows, cols = rng.randrange(1, 9), rng.randrange(1, 9)
    cells = [[0 if 0 in (i, j) else rng.choice([0, rng.randrange(-32768, 32768), rng.randrange(-900, 900)])
              for j in range(cols)] for i in range(rows)]
    sides = []
    for n in (rows, cols):
        first = rng.randrange(NG)
        sides.append((first, [rng.randrange(n) for _ in range(rng.randrange(NG - first + 1))]))
    order, at, place = rng.sample(["left", "right", "array"], 3), hdr + 8, {}
    size = {"left": 4 + 2 * len(sides[0][1]), "right": 4 + 2 * len(sides[1][1]), "array": 2 * rows * cols}
    for part in order:
        at += 2 * rng.choice([0, 0, 1, 7])
        place[part] = at
        at += size[part]
    body = bytearray(at - hdr)
    struct.pack_into(">4H", body, 0, 2 * cols, place["left"], place["right"], place["array"])
    for part, (first, classes), unit, base in (("left", sides[0], 2 * cols, place["array"]),
                                               ("right", sides[1], 2, 0)):
        struct.pack_into(">HH%dH" % len(classes), body, place[part] - hdr, first, len(classes),
                         *[base + unit * c for c in classes])
    for i, row in enumerate(cells):
        struct.pack_into(">%dh" % cols, body, place["array"] - hdr + 2 * cols * i, *row)
    says = {(sides[0][0] + a, sides[1][0] + b): cells[i][j]
            for a, i in enumerate(sides[0][1]) for b, j in enumerate(sides[1][1])}
    return bytes(body), says, place


def sound_font(rng):
    apple, subs, want = rng.random() < 0.5, [], collections.Counter()
    for k in range(rng.choice([1, 1, 2, 3])):
        fmt = 2 if k == 0 or rng.random() < 0.5 else 0
        body, says = format2(rng, 8 if apple else 6)[:2] if fmt else format0(rng)
        subs.append((fmt, body))
        want.update(says)
    rng.shuffle(subs)
    return table(apple, subs), want


def broken_font(rng):
    apple = rng.random() < 0.5
    hdr = 8 if apple else 6
    body, says, place = format2(rng, hdr)
    body = bytearray(body)
    at = {k: v - hdr for k, v in place.items()}
    n = {k: struct.unpack_from(">H", body, at[k] + 2)[0] for k in ("left", "right")}
    fields = [0, 2, 4, 6, at["left"], at["left"] + 2, at["right"], at["right"] + 2]
    fields += [at[k] + 4 + 2 * rng.randrange(n[k]) for k in ("left", "right") if n[k] for _ in range(4)]
    end = hdr + len(body)
    for _ in range(rng.choice([1, 1, 1, 2])):
        f = rng.choice(fields)
        old = struct.unpack_from(">H", body, f)[0]
        new = rng.choice([0, 1, 65535, old + 1, old - 1, old + 2, old - 2, hdr + 7, hdr + 8, end, end - 2, end - 4,
                          (end - place["left"] - 4) // 2, (end - place["right"] - 4) // 2, rng.randrange(end + 4)])
        struct.pack_into(">H", body, f, (old ^ 1 if new == old else new) & 65535)
    if rng.random() < 0.3:
        body = body[:len(body) - rng.randrange(1, rng.choice([4, 20, len(body)]))]
    return table(apple, [(2, bytes(body))]), sorted(says)


# ---------------------------------------------------------------- the specification's words, read here

def value(s, hdr, l, r, harfbuzz):
    """The pair in the format 2 subtable `s` by rekha's rules, or by HarfBuzz's, and what decided it."""
    if len(s) < hdr + 8:
        return 0, "the subtable is short"
    wide, left, right, array = struct.unpack_from(">4H", s, hdr)
    if not harfbuzz and min(left, right, array) < hdr + 8:
        return 0, "an offset into the header"
    for off in (left, right):
        if off + 4 > len(s) or off + 4 + 2 * struct.unpack_from(">H", s, off + 2)[0] > len(s):
            return 0, "the subtable is short"
    row, col = (struct.unpack_from(">H", s, off + 4 + 2 * (g - struct.unpack_from(">H", s, off)[0]))[0]
                if 0 <= g - struct.unpack_from(">H", s, off)[0] < struct.unpack_from(">H", s, off + 2)[0] else None
                for off, g in ((left, l), (right, r)))
    if row is None or col is None:
        return 0, "outside a class table"
    if harfbuzz:
        # a class value of 1 is Apple's "out of bounds", and HarfBuzz asks nothing about such a glyph
        cell = array + (row + col - array) // 2 * 2
        if 1 in (row, col) or array > len(s) or row + col < array:
            return 0, "no cell"
    else:
        cell = row + col
        if wide == 0 or wide % 2:
            return 0, "no row width"
        if row not in range(array, 65536, wide):
            return 0, "not a row"
        if col not in range(0, wide, 2):
            return 0, "not a column of the row"
        for off in (left, right):
            if {cell, cell + 1} & set(range(off, off + 4 + 2 * struct.unpack_from(">H", s, off + 2)[0])):
                return 0, "inside a class table"
    return (struct.unpack_from(">h", s, cell)[0], "a cell") if cell + 2 <= len(s) else (0, "past the end")


# ---------------------------------------------------------------- the two readers

def rekha(jobs):
    job = b"".join(struct.pack("<I", len(f)) + f + struct.pack("<I", len(p))
                   + struct.pack("<%dI" % (2 * len(p)), *[g for pair in p for g in pair]) for f, p in jobs)
    for name, data in (("_kern_f2_dump.cyr", DUMPER.encode()), ("_kern_f2_job", job)):
        with open(os.path.join(OUT, name), "wb") as fh:
            fh.write(data)
    subprocess.run(["cyrius", "build", "build/_kern_f2_dump.cyr", "build/_kern_f2_dump"], cwd=REPO, check=True,
                   stdout=subprocess.DEVNULL)
    subprocess.run([os.path.join(OUT, "_kern_f2_dump")], cwd=REPO, check=True)
    raw = open(os.path.join(OUT, "_kern_f2_out"), "rb").read()
    v, at, res = struct.unpack("<%di" % (len(raw) // 4), raw), 0, []
    for _, pairs in jobs:
        res.append(v[at:at + len(pairs)])
        at += len(pairs)
    assert at == len(v), "the dumper answered %d of %d pairs" % (len(v), at)
    return res


def harfbuzz(font, pairs, apart):
    f, buf = hb.Font(hb.Face(font)), hb.Buffer()
    buf.add_codepoints([CHARS + g for l, r in pairs for g in (l, r, apart)])
    buf.direction, buf.script, buf.language = "ltr", "Latn", "en"
    hb.shape(f, buf)
    adv = [p.x_advance for p in buf.glyph_positions]
    assert len(adv) == 3 * len(pairs)
    return [adv[i] + adv[i + 1] - 1000 for i in range(0, len(adv), 3)]


def report(name, pairs, want, hb_want, got, shaped, bad):
    for pair, w, hw, g, s in zip(pairs, want, hb_want, got, shaped):
        if g != w or s != hw or g not in (0, s):
            bad.append(pair)
            if len(bad) <= 10:
                print("  %s, pair %s: rekha %d, by its rules %d; HarfBuzz %d, by its own %d" % (name, pair, g, w, s, hw))


# ---------------------------------------------------------------- the three runs

def some_pairs(rng, listed, inside, anywhere):
    """Pairs of glyphs both class tables list, and pairs of any: each once."""
    pairs = set(rng.sample(listed, min(inside, len(listed))))
    return sorted(pairs | {(rng.randrange(NG), rng.randrange(NG)) for _ in range(anywhere)})


def run_sound():
    jobs, wants, forms = [], [], collections.Counter()
    for i in range(SOUND):
        rng = random.Random(125000 + i)
        kern, says = sound_font(rng)
        listed = sorted(says)
        pairs = some_pairs(rng, listed, 250, 250)
        jobs.append((face(NG, kern), pairs))
        wants.append([says.get(p, 0) for p in pairs])
        forms["Apple" if kern[1] else "Microsoft"] += 1
    bad, asked = [], sum(len(p) for _, p in jobs)
    for i, ((font, pairs), want, got) in enumerate(zip(jobs, wants, rekha(jobs))):
        report("sound font %d" % i, pairs, want, want, got, harfbuzz(font, pairs, APART), bad)
    print("sound  %d fonts (%d Microsoft, %d Apple), %d pairs, %d of them kerned: %d differ"
          % (len(jobs), forms["Microsoft"], forms["Apple"], asked, sum(v != 0 for w in wants for v in w), len(bad)))
    return len(bad)


def run_broken():
    jobs, wants, by, parted = [], [], collections.Counter(), collections.Counter()
    for i in range(BROKEN):
        rng = random.Random(225000 + i)
        kern, listed = broken_font(rng)
        hdr, sub = (8, kern[8:]) if kern[1] else (6, kern[4:])
        pairs = some_pairs(rng, listed, 200, 100)
        ours, theirs = [[value(sub, hdr, l, r, side) for l, r in pairs] for side in (False, True)]
        for (v, why), (w, _) in zip(ours, theirs):
            by[why] += 1
            parted[why] += v != w
        jobs.append((face(NG, kern), pairs))
        wants.append(([v for v, _ in ours], [v for v, _ in theirs]))
    bad, asked = [], sum(len(p) for _, p in jobs)
    for i, ((font, pairs), want, got) in enumerate(zip(jobs, wants, rekha(jobs))):
        report("broken font %d" % i, pairs, want[0], want[1], got, harfbuzz(font, pairs, APART), bad)
    print("broken %d fonts, %d pairs, %d HarfBuzz answers and rekha does not: %d mismatched"
          % (len(jobs), asked, sum(parted.values()), len(bad)))
    for why in sorted(by):
        print("  %-26s %7d pairs, %5d of them HarfBuzz's" % (why, by[why], parted[why]))
    return len(bad)


def run_files(where):
    """Every glyph with every glyph, of each font under `where` that has a format 2 subtable."""
    fonts = asked = kerned = 0
    bad = []
    for path in sorted(p for e in ("ttf", "otf") for p in glob.glob(os.path.join(where, "**", "*." + e), recursive=True)):
        with open(path, "rb") as fh:
            data = fh.read()
        tables = {}
        for i in range(struct.unpack_from(">H", data, 4)[0]):
            tag, _, at, size = struct.unpack_from(">4sIII", data, 12 + 16 * i)
            tables[tag] = data[at:at + size]
        kern = tables.get(b"kern", b"")
        if 2 not in formats(kern):
            continue
        ng = struct.unpack_from(">H", tables[b"maxp"], 4)[0]
        assert ng <= 700, "%s: %d glyphs, too many to ask every pair of" % (path, ng)
        pairs = [(l, r) for l in range(ng) for r in range(ng)]
        got = rekha([(data, pairs)])[0]
        # its own tables may map no character to a glyph, so HarfBuzz is given its `kern` in a font that does
        shaped = harfbuzz(face(ng, kern), pairs, ng)
        report(os.path.basename(path), pairs, shaped, shaped, got, shaped, bad)
        fonts, asked, kerned = fonts + 1, asked + len(pairs), kerned + sum(v != 0 for v in shaped)
    print("files  %d with a format 2 subtable, %d pairs, %d of them kerned: %d differ"
          % (fonts, asked, kerned, len(bad)))
    return len(bad) + (fonts == 0)


def formats(kern):
    """The format of each subtable, stepping by the declared lengths."""
    if len(kern) < 8:
        return []
    apple, found = kern[:4] == b"\0\1\0\0", []
    n, at = (struct.unpack_from(">I", kern, 4)[0], 8) if apple else (struct.unpack_from(">H", kern, 2)[0], 4)
    while n and at + 8 <= len(kern):
        size = struct.unpack_from(">I" if apple else ">H", kern, at + (0 if apple else 2))[0]
        found.append(kern[at + (5 if apple else 4)])
        n, at = n - 1, at + max(size, 1)
    return found


def main(argv):
    print("HarfBuzz %s" % hb.version_string())
    bad = run_files(argv[1]) if len(argv) > 1 else run_sound() + run_broken()
    print("kern_f2_diff: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        import uharfbuzz as hb
    except ImportError:
        sys.exit("kern_f2_diff: needs uharfbuzz (scripts/requirements-differentials.txt)")
    sys.exit(main(sys.argv))

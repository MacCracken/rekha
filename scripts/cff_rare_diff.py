#!/usr/bin/env python3
"""cff_rare_diff.py — the two CFF structures no surveyed font carries, against FreeType and fontTools (rekha 1.2.4).

    python3 scripts/cff_rare_diff.py        # needs fontTools; exits non-zero on any mismatch

  charset   a `seac` (the four-argument endchar) names its two glyphs by Standard Encoding code, and the
            font's charset turns each into a glyph. Predefined charsets 1 (Expert) and 2 (ExpertSubset), and 0
            (ISOAdobe) as the control: every code as the base, every code as the accent, and 400 random pairs.
            Every point of every glyph must be FreeType's and fontTools', and a pair they cannot place empty.
            ⚠ A code Standard Encoding leaves unassigned is .notdef to both; to rekha, and to HarfBuzz, it is
            no glyph and the whole is refused (0.4.7), so those are held to empty and counted apart.
            FreeType draws the accent first, the other two the base: its halves are swapped to compare.
  fdselect  CFF2's FDSelect format 4 over random ranges, each Font DICT drawing something else through its own
            local subroutine. Every point must be fontTools'. ⚠ FreeType 2.14.3 does not read format 4: it is
            asked about a twin of each font, the same ranges in format 3.

⚠ A sound font only: what rekha refuses in each is programs/cff_test.cyr's and programs/cff2_test.cyr's.
⛔ Builds a throwaway Cyrius program under build/ (gitignored). Run from the repo root.
"""
import io
import os
import random
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cff2_wide_diff as wide  # noqa: E402  (its CFF2 writers)
import cff_fontmatrix_diff as cff1  # noqa: E402  (its CFF writers)
import ftshim as ft  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "build")
CHARSETS = [(0, "ISOAdobe", 229), (1, "Expert", 166), (2, "ExpertSubset", 87)]
FDSELECTS = 60

# Reads "build/_cff_rare_job": per font its length (u32, little-endian) and bytes. Writes, for each glyph of
# each, the point count and then every x, y as i32.
DUMPER = r'''include "programs/prelude.cyr"

fn put(out, at, v): i64 { store32(out + at, v); return at + 4; }

fn main(): i64 {
    alloc_init();
    var cap = 67108864;
    var buf = alloc(cap);
    var out = alloc(cap);
    var n = file_read_all("build/_cff_rare_job", buf, cap);
    var p = 0;
    var at = 0;
    while (p < n) {
        var len = load32(buf + p) & 0xFFFFFFFF;
        var f = rekha_font_open(buf + p + 4, len);
        var g = 0;
        while (g < rekha_glyph_count(f)) {
            var o = rekha_load_glyph(f, g);
            var np = rekha_outline_n_points(o);
            at = put(out, at, np);
            var i = 0;
            while (i < np) {
                at = put(out, at, load64(rekha_outline_xs(o) + i * 8));
                at = put(out, at, load64(rekha_outline_ys(o) + i * 8));
                i = i + 1;
            }
            g = g + 1;
        }
        p = p + 4 + len;
    }
    file_write_all("build/_cff_rare_out", out, at);
    return 0;
}

var exit_code = main();
syscall(60, exit_code);
'''


def face(ng, tag, table):
    head = bytearray(54)
    struct.pack_into(">I", head, 0, 0x10000)
    struct.pack_into(">H", head, 18, 1000)
    hhea = bytearray(36)
    struct.pack_into(">I", hhea, 0, 0x10000)
    struct.pack_into(">H", hhea, 34, 1)
    return wide.sfnt({"head": bytes(head), "hhea": bytes(hhea), "maxp": struct.pack(">IH", 0x5000, ng),
                      "hmtx": struct.pack(">Hh", 500, 0) + bytes(2 * (ng - 1)), tag: table})


def triangle(k):
    return cff1.t2num(k + 1) + cff1.t2num(2 * k + 3) + b"\x15" + cff1.t2num(7) + cff1.t2num(0) \
        + cff1.t2num(0) + cff1.t2num(9 + k) + b"\x05"


# ---------------------------------------------------------------- charsets

def charset_font(cset, plain, pairs):
    """`plain` glyphs that draw, then one seac per (base code, accent code)."""
    glyphs = [b"\x0e"] + [triangle(g) + b"\x0e" for g in range(1, plain)]
    glyphs += [b"".join(map(cff1.t2num, (100, 200, b, a))) + b"\x0e" for b, a in pairs]
    head, name, none = b"\x01\x00\x04\x04", cff1.index16([b"T"]), cff1.index16([])
    cs = cff1.index16(glyphs)
    at = len(head) + len(name) + len(cff1.index16([bytes(23)])) + 2 * len(none)
    top = cff1.dop(cset) + b"\x0f" + cff1.dop(at) + b"\x11" + cff1.dop(0) + cff1.dop(at + len(cs)) + b"\x12"
    assert len(top) == 23
    return face(len(glyphs), "CFF ", head + name + cff1.index16([top]) + none + none + cs)


def charset_fonts():
    from fontTools.encodings.StandardEncoding import StandardEncoding
    rng = random.Random(124)
    fonts = []
    for cset, _, most in CHARSETS:
        plain = {0: 150, 1: 48, 2: 43}[cset]            # the last SID Standard Encoding names is 149
        named = [32, 44, 45, 46, 58, 59, 164, 174, 175]  # the nine the Expert charsets have
        pairs = [(c, 32) for c in range(256)] + [(32, c) for c in range(256)]
        pairs += [(rng.choice(named), rng.choice(named)) for _ in range(200)]
        pairs += [(rng.randrange(256), rng.randrange(256)) for _ in range(200)]
        room = most - plain
        for i in range(0, len(pairs), room):
            part = pairs[i:i + room]
            no_code = {plain + k for k, pair in enumerate(part) if ".notdef" in [StandardEncoding[c] for c in pair]}
            fonts.append((cset, charset_font(cset, plain, part), no_code))
    return fonts


# ---------------------------------------------------------------- FDSelect

def fdselect(fmt, ranges, ng):
    size, one = (">I", ">IH") if fmt == 4 else (">H", ">HB")
    return bytes([fmt]) + struct.pack(size, len(ranges)) + b"".join(struct.pack(one, *r) for r in ranges) \
        + struct.pack(size, ng)


def cff2_font(ng, nfd, sel):
    """Every glyph moves, then calls local subroutine 0, which is its own Font DICT's."""
    cs = wide.index32([wide.cs(g % 90, g % 70, b"\x15", -107, b"\x0a") for g in range(ng)])
    at = 5 + 20 + 4                                       # header, Top DICT, an empty Global Subr INDEX
    cs_at, at = at, at + len(cs)
    sel_at, at = at, at + len(sel)
    privs, fds = b"", []
    for fd in range(nfd):
        priv = wide.dop(6) + b"\x13"                      # Subrs, right behind this Private DICT
        fds.append(wide.dop(len(priv)) + wide.dop(at + len(privs)) + b"\x12")
        privs += priv + wide.index32([wide.cs(20 + fd, 0, 0, 30 + 2 * fd, b"\x05")])
    at += len(privs)
    top = wide.dop(cs_at) + b"\x11" + wide.dop(at) + b"\x0c\x24" + wide.dop(sel_at) + b"\x0c\x25"
    assert len(top) == 20
    return face(ng, "CFF2", bytes([2, 0, 5]) + struct.pack(">H", 20) + top + bytes(4) + cs + sel + privs
                + wide.index32(fds))


def fdselect_fonts():
    fonts = []
    for i in range(FDSELECTS):
        rng = random.Random(4000 + i)
        ng = rng.choice([1, 2, 3, 60, 300, 2000])
        nfd = rng.choice([1, 2, 7, 200])
        cuts = sorted(rng.sample(range(1, ng), rng.randrange(0, ng) if rng.random() < 0.8 else ng - 1))
        ranges = [(first, rng.randrange(nfd)) for first in [0] + cuts]
        fonts.append([cff2_font(ng, nfd, fdselect(fmt, ranges, ng)) for fmt in (4, 3)])
    return fonts


# ---------------------------------------------------------------- the three readers

def rekha(fonts):
    for name, data in (("_cff_rare_dump.cyr", DUMPER.encode()),
                       ("_cff_rare_job", b"".join(struct.pack("<I", len(f)) + f for f in fonts))):
        with open(os.path.join(OUT, name), "wb") as fh:
            fh.write(data)
    subprocess.run(["cyrius", "build", "build/_cff_rare_dump.cyr", "build/_cff_rare_dump"], cwd=REPO, check=True,
                   stdout=subprocess.DEVNULL)
    subprocess.run([os.path.join(OUT, "_cff_rare_dump")], cwd=REPO, check=True)
    raw = open(os.path.join(OUT, "_cff_rare_out"), "rb").read()
    v, at, res = struct.unpack("<%di" % (len(raw) // 4), raw), 0, []
    for f in fonts:
        glyphs = []
        for _ in range(glyph_count(f)):
            n = v[at]
            glyphs.append(list(zip(v[at + 1:at + 1 + 2 * n:2], v[at + 2:at + 2 + 2 * n:2])))
            at += 1 + 2 * n
        res.append(glyphs)
    assert at == len(v)
    return res


def glyph_count(font):
    from fontTools.ttLib import TTFont
    return TTFont(io.BytesIO(font), lazy=True)["maxp"].numGlyphs


def freetype(font):
    f, res = ft.load_face(font), []
    for g in range(glyph_count(font)):
        try:
            pts = ft.design_outline(f, g)[0]
            v = struct.unpack("<%dq" % (len(pts) // 8), pts)
            res.append(list(zip(v[::2], v[1::2])))
        except ft.FTError:
            res.append([])
    ft.done(f)
    return res


def fonttools(font):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.ttLib import TTFont
    t, res = TTFont(io.BytesIO(font)), []
    gs = t.getGlyphSet()
    for name in t.getGlyphOrder():
        pen = DecomposingRecordingPen(gs)
        try:
            gs[name].draw(pen)
            res.append([p for op, args in pen.value for p in args if op != "closePath"])
        except KeyError:                                  # a code with no name, or a name the font has not
            res.append([])
    return res


def compare(label, fonts, asked, no_code=None):
    """fonts: what rekha reads. asked: [(name, [glyphs per font])] of the references. no_code: per font, the
    glyphs rekha must leave empty whatever they answer."""
    got = rekha(fonts)
    glyphs = sum(map(len, got))
    drawn = sum(1 for f in got for g in f if g)
    bad = 0
    for name, ref in asked:
        for i, (a, b) in enumerate(zip(got, ref)):
            for g, (x, y) in enumerate(zip(a, b)):
                if x != ([] if no_code and g in no_code[i] else y):
                    bad += 1
                    if bad <= 6:
                        print("    font %d glyph %d: rekha %s, %s %s" % (i, g, x, name, y))
            assert len(a) == len(b)
    print("%-21s %2d fonts, %5d glyphs, %5d of them drawn%s: %d mismatched against %s"
          % (label, len(fonts), glyphs, drawn, ", %d with an unassigned code" % sum(map(len, no_code)) if no_code
             else "", bad, " and ".join(n for n, _ in asked)))
    return bad


def main():
    os.makedirs(OUT, exist_ok=True)
    print("FreeType " + ft.version_string())
    bad = 0
    made = charset_fonts()
    for cset, name, _ in CHARSETS:
        fonts = [f for c, f, _ in made if c == cset]
        bad += compare("charset " + name, fonts, [("FreeType", [[g[3:] + g[:3] for g in freetype(f)] for f in fonts]),
                                                  ("fontTools", [fonttools(f) for f in fonts])],
                       [n for c, _, n in made if c == cset])
    pairs = fdselect_fonts()
    bad += compare("FDSelect format 4", [a for a, _ in pairs],
                   [("fontTools", [fonttools(a) for a, _ in pairs]),
                    ("FreeType's format 3", [freetype(b) for _, b in pairs])])
    print("cff_rare_diff: " + ("PASS" if bad == 0 else "FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

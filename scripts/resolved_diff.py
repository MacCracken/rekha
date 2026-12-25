#!/usr/bin/env python3
"""resolved_diff.py — the advances a glyph is drawn with, its right side bearing, and kerning that follows the
axes, against FreeType, HarfBuzz and fontTools (rekha 1.3.0).

    python3 scripts/resolved_diff.py              # fonts built here
    python3 scripts/resolved_diff.py <directory>  # the fonts there; needs FreeType 2.14.x and uharfbuzz, as both do

rekha_advance_width_resolved, rekha_advance_height_resolved, rekha_right_side_bearing and rekha_kern_pair_varied, at
the default place and off it.

  advances  FreeType's loaded glyph, unscaled and unhinted. On a varied face with no HVAR (or VVAR) the number is in
            `gvar`: it must be what fontTools' tuples add up to, rounded once, and both libraries' own answer.
  bearings  the spec's formula on the font's tables at the default place, plus what fontTools reads out of HVAR's
            map where there is one; otherwise the width just checked less the right edge of the outline FreeType loads.
            ⚠ FreeType cuts a fractional CFF point where rekha rounds it, so there rekha's may be the one unit less,
            when fontTools' exact edge rounds to rekha's.
  kerning   the value records fontTools decompiles, each with its row of GDEF's store; in the built fonts HarfBuzz's
            shaping too. ⚠ rekha takes every `kern` feature's lookups and a shaper one script's, so for a real font
            fontTools is the only reference (scripts/gpos_kern_diff.py says the same).
  broken    built fonts with bytes of GDEF, or of the rows a kern names, changed. Broken, below, has rekha's rules for
            such a store a second time, and rekha must kern by them. HarfBuzz's kern must be the same but for five
            causes, each counted, and in all but the third its number must be the one the cause gives: an axis at 0
            under a region out of order there, which it takes as 0 where the spec and FreeType leave the axis out; a
            subtable whose rows run past the table, for which it drops the store and rekha those rows; a region past
            the list, or a list over more or fewer axes than fvar, for which rekha drops the store, as FreeType drops
            HVAR's, and it reads on; a minor version past 3, which the spec says to read as 3 and it reads a draft 1.4
            header out of, with no store; and a delta past 2^20 units, which rekha refuses.

⚠ HALVES. All three round half up, but each carries the sum in its own number of bits. A number next to a half may go
either way. HarfBuzz's coordinates have 14, which over 92 axes is a quarter of a unit (1.3.1, Amstelvar): where its
advance is not rekha's it must be fontTools' at HarfBuzz's own coordinates. ⚠ AND FREETYPE ROUNDS AN ADVANCE'S TWO
ENDS APART, so a varied one is often a unit off the sum rounded once: its two ends must be fontTools' two. Each is
counted. (Where HarfBuzz's coordinates are all 0 it is at the default, and a composite's advance its own hmtx one.)
⛔ Nothing else may differ, but where FreeType's 16 bits wrap: an advance that HVAR or VVAR takes below 0, where rekha
answers 0, and an end that gvar moves by 32,768 or more. Where its avar 2.0 wraps, its axes are put right first
(avar2_diff.set_axes); one built font in three has such a table.
⚠ TWO FAULTS OF HARFBUZZ 15.0.0, both gone from 15.2.0's source, on varied advances without HVAR. A font keeps the
scalar of a shared peak and answers with it for a later glyph whose tuple has the same peak and a region of its own,
so each glyph is asked of a new font; one with two such tuples, its own or its components', still may differ. And a
composite that takes the metrics of another composite which takes nobody's is 0 wide. Where HarfBuzz differs and one of
the two is there to see, it is counted, and FreeType and fontTools are the reference.
A directory's glyf faces with an HVAR are asked again with it taken out, which is how a real `gvar` is measured:
no face at hand comes without one.
⛔ Builds a throwaway Cyrius program under build/ (gitignored). Run from the repo root.
"""
import collections
import contextlib
import copy
import glob
import io
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftshim  # noqa: E402
import avar2_diff  # noqa: E402
import gpos_kern_diff as gk  # noqa: E402
import outline_diff as od  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "build")
BUILT, KERNED, BROKEN, PLACES = 400, 300, 1500, 3
POINTS = 4096                          # the most points an outline of rekha's has
MOST = 1 << 20                         # REKHA_VAR_MAXDELTA: a row that moves a number further moves it nowhere
CHARS = 0x100000                       # glyph g is character CHARS + g, in a private-use plane
EXACT = 1 / 512                        # how near a half a sum may round the other way

# Reads "job" in its working directory: per question the font's length (0: the font before) and bytes, an axis count and
# each value, a pair count and each pair, all u32 but the values, i32. Writes i32 to "out": whether it opens; then for
# each glyph the three numbers, each with its error code; then each pair's varied kern and its default one. ⭐ Every
# second question is asked backwards, the pairs before the glyphs: whichever number a font is asked for first after its
# axes move is the one that has avar 2.0's store read (1.3.1).
DUMPER = r'''include "programs/prelude.cyr"

var g_out = 0;
var g_at = 0;

fn put(v): i64 {
    store32(g_out + g_at, v);
    g_at = g_at + 4;
    return 0;
}

fn u32(p): i64 { return load32(p) & 0xFFFFFFFF; }

fn glyph(f, g, at, back): i64 {
    var k = 0;
    while (k < 3) {
        var what = k;
        if (back != 0) { what = 2 - k; }
        g_at = at + what * 8;
        if (what == 0) { put(rekha_advance_width_resolved(f, g)); }
        if (what == 1) { put(rekha_advance_height_resolved(f, g)); }
        if (what == 2) { put(rekha_right_side_bearing(f, g)); }
        put(rekha_font_error(f));
        k = k + 1;
    }
    return 0;
}

fn pair(f, q, at): i64 {
    g_at = at;
    put(rekha_kern_pair_varied(f, u32(q), u32(q + 4)));
    return put(rekha_kern_pair(f, u32(q), u32(q + 4)));
}

fn main(): i64 {
    alloc_init();
    var cap = 536870912;
    var buf = alloc(cap);
    g_out = alloc(cap);
    var n = file_read_all("job", buf, cap);
    var p = 0;
    var data = 0;
    var len = 0;
    var back = 1;
    while (p < n) {
        back = 1 - back;
        if (u32(buf + p) != 0) {
            len = u32(buf + p);
            data = buf + p + 4;
            p = p + len;
        }
        p = p + 4;
        var f = rekha_font_open(data, len);
        put(f != 0);
        var axes = u32(buf + p);
        p = p + 4;
        var k = 0;
        while (k < axes) {
            var v = u32(buf + p);
            if (v > 0x7FFFFFFF) { v = v - 0x100000000; }
            rekha_var_set_axis(f, k, v);
            p = p + 4;
            k = k + 1;
        }
        var ng = rekha_glyph_count(f);
        var pairs = u32(buf + p);
        p = p + 4;
        var from = g_at;
        var i = 0;
        if (back == 0) {
            while (i < ng) { glyph(f, i, from + i * 24, 0); i = i + 1; }
            i = 0;
            while (i < pairs) { pair(f, buf + p + i * 8, from + ng * 24 + i * 8); i = i + 1; }
        } else {
            i = pairs;
            while (i > 0) { i = i - 1; pair(f, buf + p + i * 8, from + ng * 24 + i * 8); }
            i = ng;
            while (i > 0) { i = i - 1; glyph(f, i, from + i * 24, 1); }
        }
        g_at = from + ng * 24 + pairs * 8;
        p = p + pairs * 8;
    }
    var fd = syscall(2, "out", 577, 420);
    var w = 0;
    while (w < g_at) {
        var got = syscall(1, fd, g_out + w, g_at - w);
        if (got <= 0) { return 1; }
        w = w + got;
    }
    return 0;
}

var exit_code = main();
syscall(60, exit_code);
'''


def build():
    with open(os.path.join(OUT, "_resolved_dump.cyr"), "w") as fh:
        fh.write(DUMPER)
    subprocess.run(["cyrius", "build", "build/_resolved_dump.cyr", "build/_resolved_dump"], cwd=REPO, check=True,
                   stdout=subprocess.DEVNULL)


def ask(jobs):
    """[(font bytes, axis values, glyph count, pairs)] -> per job (glyph rows, [(varied, default)]), or None."""
    last = None
    with tempfile.TemporaryDirectory(prefix="resolved_diff.") as d:
        with open(os.path.join(d, "job"), "wb") as fh:
            for font, axes, _, pairs in jobs:
                fh.write(struct.pack("<I", 0 if font is last else len(font)) + (b"" if font is last else font))
                fh.write(struct.pack("<I%di" % len(axes), len(axes), *axes))
                fh.write(struct.pack("<I%dI" % (2 * len(pairs)), len(pairs), *[g for q in pairs for g in q]))
                last = font
        subprocess.run([os.path.join(OUT, "_resolved_dump")], cwd=d, check=True)
        raw = open(os.path.join(d, "out"), "rb").read()
    v, at, res = struct.unpack("<%di" % (len(raw) // 4), raw), 0, []
    for _, _, ng, pairs in jobs:
        at += 1
        if not v[at - 1]:
            res.append(None)
            at += 2 * len(pairs)
            continue
        rows = [v[at + 6 * g:at + 6 * g + 6] for g in range(ng)]
        at += 6 * ng
        res.append((rows, [v[at + 2 * i:at + 2 * i + 2] for i in range(len(pairs))]))
        at += 2 * len(pairs)
    assert at == len(v), "the dumper wrote %d numbers and %d were read" % (len(v), at)
    return res


def up(x):
    return math.floor(x + 0.5)


def near(x, slack):
    """Whether x is within `slack` of a half."""
    return abs(x - math.floor(x) - 0.5) <= slack


# ---------------------------------------------------------------- the references for metrics
class Tables(object):
    """What fontTools reads of one font, and FreeType's and HarfBuzz's faces of it."""

    def __init__(self, data):
        from fontTools.ttLib import TTFont
        self.data, self.tt = data, TTFont(io.BytesIO(data), lazy=True)
        self.order = self.tt.getGlyphOrder()
        self.gid = {n: i for i, n in enumerate(self.order)}
        self.axes = [a.axisTag for a in self.tt["fvar"].axes] if "fvar" in self.tt else []
        self.glyf = self.tt["glyf"] if "glyf" in self.tt else None
        self.face, self.hb, self.drawn = ftshim.load_face(data), None, None

    def leaf(self, g):
        """The glyph whose metrics g is drawn with."""
        lent = [c.glyphName for c in self.parts(g) if c.flags & 0x200]
        return self.leaf(self.gid[lent[-1]]) if lent else g

    def parts(self, g):
        glyph = self.glyf[self.order[g]]
        return glyph.components if glyph.isComposite() else []

    def scaled(self, g):
        return any(hasattr(c, "transform") or self.scaled(self.gid[c.glyphName]) for c in self.parts(g))

    def edge(self, name, where):
        """The greatest x of a CFF glyph's points as its charstring has them at the place, fractions and all."""
        from fontTools.pens.boundsPen import ControlBoundsPen
        if self.drawn is None or self.drawn[0] != where:
            self.drawn = where, self.tt.getGlyphSet(location=where or None, normalized=True)
        pen = ControlBoundsPen(self.drawn[1])
        self.drawn[1][name].draw(pen)
        return pen.bounds[2] if pen.bounds else 0

    def one_peak(self, g):
        """Whether two tuples of glyph g and all it is made of have one peak and two regions."""
        seen, todo, regions = set(), [g], set()
        while todo:
            q = todo.pop()
            if q not in seen:
                seen.add(q)
                todo += [self.gid[c.glyphName] for c in self.parts(q)]
                regions |= {tuple(sorted(v.axes.items())) for v in self.tt["gvar"].variations.get(self.order[q], [])}
        return len({tuple((tag, peak) for tag, (_, peak, _) in q) for q in regions}) < len(regions)

    def row(self, table, field, g, where):
        """How far HVAR or VVAR moves glyph g's advance, exactly."""
        from fontTools.varLib.varStore import VarStoreInstancer
        v, name = self.tt[table].table, self.order[g]
        index = getattr(v, field)
        return VarStoreInstancer(v.VarStore, self.tt["fvar"].axes, where)[index.mapping[name] if index else g]

    def phantoms(self, g, where):
        """How far `gvar` moves glyph g's phantom points, exactly: the left and right x, the bottom and top y."""
        from fontTools.varLib.models import supportScalar
        ends = [0, 0, 0, 0]
        for var in () if "gvar" not in self.tt else self.tt["gvar"].variations.get(self.order[g], []):
            s = supportScalar(where, var.axes)
            if s:
                left, right, top, bottom = [q or (0, 0) for q in var.coordinates[-4:]]
                ends = [e + s * v for e, v in zip(ends, (left[0], right[0], bottom[1], top[1]))]
        return ends


def slot(face, g):
    """FreeType's glyph, unscaled and unhinted: its slot."""
    import ctypes
    ftshim.load_flags(face, g, ftshim.FT_LOAD_NO_SCALE | ftshim.FT_LOAD_NO_HINTING | ftshim.FT_LOAD_NO_BITMAP)
    return ctypes.cast(face.rec.glyph, ctypes.POINTER(ftshim.FT_GlyphSlotRec)).contents


def metrics(t, axes, rows, n, say):
    """Every glyph of the font at one place, `axes` in 16.16 user values ([] = as it opens)."""
    import uharfbuzz as hb
    from fontTools.varLib.varStore import VarStoreInstancer
    where = {}
    if axes:
        n["wrapped"] += avar2_diff.set_axes(t.face, t.data, axes)
        coords = ftshim.blend_axes(t.face, len(axes))
        where = {a: v / 65536 for a, v in zip(t.axes, coords) if v}
        t.hb = t.hb or hb.Face(t.data)
    hvar = t.tt["HVAR"].table if where and "HVAR" in t.tt else None
    tall = "vmtx" in t.tt
    hphantom = where and t.glyf is not None and hvar is None
    vphantom = where and t.glyf is not None and tall and "VVAR" not in t.tt
    rmap = hvar.RsbMap.mapping if hvar is not None and hvar.RsbMap else None
    store = VarStoreInstancer(hvar.VarStore, t.tt["fvar"].axes, where) if rmap else None
    hmtx = t.tt["hmtx"]
    for g, (w, we, h, he, r, re) in enumerate(rows):
        name = t.order[g]
        n["glyphs"] += 1
        s = slot(t.face, g)
        lf = g if t.glyf is None else t.leaf(g)
        n["another's metrics"] += lf != g
        ends, shaper = (0, 0, 0, 0), None
        if hphantom or vphantom:
            ends = t.phantoms(lf, where)
            shaper = hb.Font(t.hb)              # one for each glyph: see the head
            shaper.set_var_coords_design([v / 65536 for v in axes])

        def advance(kind, got, code, base, moved, low, high, ft, shaped, down=False):
            if not moved:
                under = ft > 0x7FFF and base + t.row(*(("VVAR", "AdvHeightMap") if down else ("HVAR", "AdvWidthMap")),
                                                     lf, where) < 0
                n["below 0"] += under
                if code or got != (0 if under else ft):
                    say("%s of %s: rekha %d (code %d), FreeType %d" % (kind, name, got, code, ft))
                return
            n["from gvar"] += 1
            exact = base + high - low
            want = max(0, up(exact))
            if code or (got != want and not (near(exact, EXACT) and abs(got - want) == 1)):
                say("%s of %s: rekha %d (code %d), fontTools %.4f" % (kind, name, got, code, exact))
            wide = (low + 32768) % 65536 - 32768, (high + 32768) % 65536 - 32768        # its deltas are 16.16
            n["past 32768"] += abs(low - wide[0]) + abs(high - wide[1]) > 1
            ends = base + up(wide[1]) - up(wide[0])
            if abs(ft - (max(0, ends) if down else ends)) > near(high, EXACT) + near(low, EXACT):
                say("%s of %s: FreeType %d, not %.4f - %.4f" % (kind, name, ft, base + wide[1], wide[0]))
            n["two roundings"] += got != max(0, ft)
            if got != shaped:
                its = [(a, v) for a, v in zip(t.axes, shaper.get_var_coords_normalized()) if v]
                there = t.phantoms(lf, dict(its))[2 * down:][:2]
                if not its and shaped == t.tt["vmtx" if down else "hmtx"][name][0]:
                    n["default in HarfBuzz"] += 1
                elif abs(max(0, base + there[1] - there[0]) - shaped) <= 0.5 + EXACT:
                    n["coordinates HarfBuzz"] += 1
                elif shaped == 0 and lf != g and t.parts(lf) or t.one_peak(g):
                    n["faults of HarfBuzz"] += 1
                else:
                    say("%s of %s: rekha %d, HarfBuzz %d, exactly %.4f" % (kind, name, got, shaped, exact))

        advance("the advance width", w, we, hmtx[t.order[lf]][0], hphantom, ends[0], ends[1],
                s.metrics.horiAdvance, shaper.get_glyph_h_advance(g) if hphantom else 0)
        if tall:
            n["heights"] += 1
            advance("the advance height", h, he, t.tt["vmtx"][t.order[lf]][0], vphantom, ends[2], ends[3],
                    s.metrics.vertAdvance, -shaper.get_glyph_v_advance(g) if vphantom else 0, True)
        elif h or he != 4:
            say("the advance height of %s: rekha %d (code %d) with no vmtx" % (name, h, he))

        n["bearings"] += 1
        edge = max([s.outline.points[i].x for i in range(s.outline.n_points)], default=None)
        less = more = 0                         # how far under and over the references' it may be
        if t.glyf is not None and (not where or rmap):
            # the header's box and hmtx, the instance's own part being the map's
            box, me = t.glyf[t.order[lf]], t.glyf[name]
            xmin = box.xMin if box.numberOfContours else 0
            want = hmtx[t.order[lf]][0] - hmtx[t.order[lf]][1] + xmin - (me.xMax if me.numberOfContours else 0)
            if rmap:
                d = store[rmap[name]]
                n["by the map"] += 1
                less = more = near(d, EXACT)
                want += up(d)
        elif edge is None:
            want = w - (hmtx[t.order[lf]][1] if t.glyf is not None else 0)
        else:
            want = w - edge
            n["by the outline"] += 1
            if t.glyf is None:                  # FreeType cuts a fractional point; rekha rounds it
                less = r != want and up(t.edge(name, where)) - edge
            elif where and t.scaled(g):         # each rounds a scaled component its own way (outline_diff.py)
                less = more = 1
        if (r, re) == (0, 1) and s.outline.n_points > POINTS and (t.glyf is None or where and not rmap):
            n["too many points"] += 1           # rekha loads no such outline (docs/development/roadmap.md)
        elif re or not want - less <= r <= want + more:
            say("the bearing of %s: rekha %d (code %d), the references %d" % (name, r, re, want))
        elif r != want:
            n["bearings a unit off"] += 1


# ---------------------------------------------------------------- the references for kerning
def values(st, a, b):
    """The first value record of the pair in one PairPos subtable, or None when it does not have the pair."""
    if st is None or a not in st.Coverage.glyphs:
        return None
    if st.Format == 1:
        for rec in st.PairSet[st.Coverage.glyphs.index(a)].PairValueRecord:
            if rec.SecondGlyph == b:
                return rec.Value1 or ()
        return None
    rec = st.Class1Record[st.ClassDef1.classDefs.get(a, 0)].Class2Record[st.ClassDef2.classDefs.get(b, 0)]
    return rec.Value1 or ()


def kerned(lookups, a, b, store):
    """[(XAdvance, its exact delta)] of every lookup that has the pair."""
    out = []
    for subs in lookups:
        for st in subs:
            v = values(st, a, b)
            if v is not None:
                dev = getattr(v, "XAdvDevice", None)
                d = store[(dev.StartSize << 16) + dev.EndSize] if store and dev and dev.DeltaFormat == 0x8000 else 0
                out.append((getattr(v, "XAdvance", 0) or 0, d))
                break
    return out


def kerning(t, lookups, pairs, axes, got, n, say, shaped=None, coords=()):
    from fontTools.varLib.varStore import VarStoreInstancer
    n["wrapped"] += avar2_diff.set_axes(t.face, t.data, axes)
    where = {a: v / 65536 for a, v in zip(t.axes, ftshim.blend_axes(t.face, len(axes)))}
    store = getattr(t.tt["GDEF"].table, "VarStore", None) if "GDEF" in t.tt else None
    its = VarStoreInstancer(store, t.tt["fvar"].axes, dict(zip(t.axes, coords))) if store else None
    store = VarStoreInstancer(store, t.tt["fvar"].axes, where) if store else None
    for i, ((a, b), (varied, default)) in enumerate(zip(pairs, got)):
        vals = kerned(lookups, t.order[a], t.order[b], store)
        base = sum(v for v, _ in vals)
        want = base + sum(up(d) for _, d in vals)
        ties = sum(near(d, EXACT) for _, d in vals)
        n["pairs"] += 1
        n["kerned"] += varied != 0
        n["moved"] += varied != default
        if default != base:
            say("pair %d %d at the default: rekha %d, fontTools %d" % (a, b, default, base))
        n["halves fontTools"] += varied != want
        if abs(varied - want) > ties:
            say("pair %d %d: rekha %d, fontTools %d" % (a, b, varied, want))
        if shaped is not None and shaped[i] != varied:
            vals = kerned(lookups, t.order[a], t.order[b], its)
            if abs(shaped[i] - base - sum(up(d) for _, d in vals)) <= sum(near(d, EXACT) for _, d in vals):
                n["coordinates HarfBuzz"] += 1
            else:
                say("pair %d %d: rekha %d, HarfBuzz %d" % (a, b, varied, shaped[i]))


# ---------------------------------------------------------------- the built fonts
def region(rng, axes):
    """One to all axes, each a tent on one side of 0, in 2.14 steps."""
    out = {}
    for tag in rng.sample(axes, rng.randint(1, len(axes))):
        peak = rng.choice((8192, 12000, 16384, 16384, 16384))
        lo, hi = 0, max(peak, rng.choice((peak, 16384)))
        if peak == 16384 and rng.random() < 0.3:
            lo = rng.choice((4096, 8192))
        side = rng.choice((1, -1))
        out[tag] = tuple(side * v / 16384 for v in ((lo, peak, hi) if side > 0 else (hi, peak, lo)))
    return out


def place(rng, axes):
    """Values of the axes, which run from -1 to 1 about 0, in 2.14 steps as 16.16."""
    return [rng.choice((rng.randint(-16384, 16384), rng.randint(-16384, 16384), 16384, -16384, 8192, 0)) * 4
            for _ in axes]


def store_of(rng, axes, tables, spread):
    """An ItemVariationStore of `tables` subtables with 1 to 12 rows, and every (outer << 16) + inner in it."""
    from fontTools.varLib import builder as vb
    regions = [region(rng, axes) for _ in range(rng.randint(1, 5))]
    data, idx = [], []
    for k in range(tables):
        use = sorted(rng.sample(range(len(regions)), rng.randint(1, len(regions))))
        rows = [[rng.randint(-spread, spread) for _ in use] for _ in range(rng.randint(1, 12))]
        data.append(vb.buildVarData(use, rows, optimize=rng.random() < 0.5))
        if rng.random() < 0.4:                  # LONG_WORDS, its long columns with numbers a short one would hold
            data[-1].NumShorts = 0x8000 | rng.randint(0, len(use))
        elif spread < 128:
            data[-1].NumShorts = rng.randint(0, len(use))
        idx += [(k << 16) + i for i in range(len(rows))]
    return vb.buildVarStore(vb.buildVarRegionList(regions, axes), data), idx


def starter(ng, axes):
    from fontTools.fontBuilder import FontBuilder
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder([".notdef"] + ["g%d" % i for i in range(1, ng)])
    fb.setupCharacterMap({CHARS + i: "g%d" % i for i in range(1, ng)})
    fb.setupNameTable({"familyName": "Resolved", "styleName": "Regular"})
    fb.setupFvar([(tag, -1, 0, 1, tag) for tag in axes], [])
    return fb


def save(fb, rng, axes, part=0.33):
    """The font's bytes; one in three has an avar 2.0, whose store moves its axes."""
    from fontTools.ttLib.tables.DefaultTable import DefaultTable
    while rng.random() < part:
        avar, _ = avar2_diff.avar_of(rng, len(axes))
        t = avar2_diff.Table(avar, len(axes), "rekha")
        if t.store and avar[6:8] != b"\0\0" and any(d for i in range(len(axes)) for _, d in t.row(i)):
            fb.font["avar"] = DefaultTable("avar")
            fb.font["avar"].data = avar
            break
    out = io.BytesIO()
    fb.setupOS2()
    fb.setupPost(keepGlyphNames=False)
    fb.font.recalcTimestamp = False
    fb.save(out)
    return out.getvalue()


def metric_font(rng):
    """Simple, blank and composite glyphs, some lending their metrics, two deep; `gvar`; often no HVAR or VVAR."""
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import otTables as ot
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    from fontTools.ttLib.tables.TupleVariation import TupleVariation
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.varLib import builder as vb
    ng, axes = rng.randint(8, 20), ["AAAA", "BBBB"][:rng.randint(1, 2)]
    fb = starter(ng, axes)
    glyphs, count, names = {}, {}, fb.font.getGlyphOrder()
    deep, loads = {}, {}                    # inside rekha's limits: 5 levels, 64 glyphs loaded for one
    for i, name in enumerate(names):
        kind = rng.random()
        deep[name], loads[name] = 0, 1
        few = [m for m in names[1:i] if deep[m] < 5 and loads[m] < 16]
        if i > 3 and kind < 0.5:
            g = Glyph()
            g.numberOfContours, g.components = -1, []
            for _ in range(rng.randint(1, 3)):
                c = GlyphComponent()
                c.glyphName, c.x, c.y = rng.choice(few), rng.randint(-200, 200), rng.randint(-200, 200)
                c.flags = 0x0002 | (0x0200 if rng.random() < 0.5 else 0)
                g.components.append(c)
                deep[name] = max(deep[name], deep[c.glyphName] + 1)
                loads[name] += loads[c.glyphName]
            count[name] = len(g.components)
        elif kind > 0.9:
            g, count[name] = Glyph(), 0
            g.numberOfContours = 0
        else:
            pen, count[name] = TTGlyphPen(None), 0
            for _ in range(rng.randint(1, 2)):
                k = rng.randint(3, 6)
                pts = [(rng.randint(-300, 900), rng.randint(-300, 900)) for _ in range(k)]
                pen.moveTo(pts[0])
                for q in pts[1:]:
                    pen.lineTo(q)
                pen.closePath()
                count[name] += k
            g = pen.glyph()
            count[name] = len(g.coordinates)
        glyphs[name] = g
    fb.setupGlyf(glyphs)
    tail = rng.choice((0, 0, 3))
    wide, high = rng.randint(300, 900), rng.randint(500, 1200)
    fb.setupHorizontalMetrics({m: (wide if i >= ng - tail else rng.randint(0, 1200), rng.randint(-100, 100))
                               for i, m in enumerate(names)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    tall = rng.random() < 0.7
    if tall:
        fb.setupVerticalMetrics({m: (high if i >= ng - tail else rng.randint(0, 1200), rng.randint(-100, 100))
                                 for i, m in enumerate(names)})
        fb.setupVerticalHeader(ascent=500, descent=-500)
    var = {}
    for m in names:
        tuples = []
        for _ in range(rng.choice((0, 1, 2, 4))):
            at = [(rng.randint(-150, 150), rng.randint(-150, 150)) for _ in range(count[m] + 4)]
            if rng.random() < 0.5:              # only some points named, a phantom among them or not
                at = [q if rng.random() < 0.6 else None for q in at]
            if any(q is not None for q in at):
                tuples.append(TupleVariation(region(rng, axes), at))
        var[m] = tuples
    fb.setupGvar(var)
    for tag, sides in (("HVAR", ("AdvWidthMap", "LsbMap", "RsbMap")), ("VVAR", ("AdvHeightMap", "TsbMap", "BsbMap"))):
        if rng.random() < 0.5 or (tag == "VVAR" and not tall):
            continue
        table = getattr(ot, tag)()
        table.Version = 0x00010000
        table.VarStore, idx = store_of(rng, axes, rng.randint(1, 3), 200)
        for j, side in enumerate(sides):
            has = j == 0 or rng.random() < 0.6
            setattr(table, side, vb.buildVarIdxMap([rng.choice(idx) for _ in names], names) if has else None)
        if tag == "VVAR":
            table.VOrgMap = None
        fb.font[tag] = newTable(tag)
        fb.font[tag].table = table
    return save(fb, rng, axes), axes


def kern_font(rng, part=0.33):
    """One or two `kern` lookups of one to three PairPos subtables, extensions some, over a store in GDEF."""
    from fontTools.otlLib import builder as ob
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import otTables as ot
    from fontTools.varLib import builder as vb
    ng, axes = 24, ["AAAA", "BBBB"][:rng.randint(1, 2)]
    fb = starter(ng, axes)
    names = fb.font.getGlyphOrder()
    fb.setupGlyf({m: TTGlyphPen(None).glyph() for m in names})
    fb.setupHorizontalMetrics({m: (500, 0) for m in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    store, idx = store_of(rng, axes, rng.randint(1, 3), 120)
    gdef = ot.GDEF()
    gdef.Version = 0x00010003
    gdef.GlyphClassDef = gdef.AttachList = gdef.LigCaretList = gdef.MarkAttachClassDef = gdef.MarkGlyphSetsDef = None
    gdef.VarStore = store
    fb.font["GDEF"] = newTable("GDEF")
    fb.font["GDEF"].table = gdef

    def value(fmt):
        v = ob.ValueRecord()
        for bit, field in enumerate(("XPlacement", "YPlacement", "XAdvance", "YAdvance")):
            if fmt >> bit & 1:
                setattr(v, field, rng.randint(-200, 200))
        for bit, field in enumerate(("XPlaDevice", "YPlaDevice", "XAdvDevice", "YAdvDevice")):
            if fmt >> bit & 16:
                dev = None
                if rng.random() < 0.8:
                    dev = vb.buildVarDevTable(rng.choice(idx + [0xFFFFFFFF, 0x00090000, 0x000000FF]))
                elif rng.random() < 0.5:
                    dev = ob.buildDevice({rng.randint(9, 20): rng.randint(-7, 7)})
                setattr(v, field, dev)
        return v

    def subtable():
        f1 = rng.choice((0x44, 0x44, 0x44, 0x04, 0x40, 0x55, 0xFF, 0x4C, 0x00))
        f2 = rng.choice((0, 0, 0, 0x04, 0x44))
        first = sorted(rng.sample(names[1:], rng.randint(1, 12)), key=names.index)
        st = ot.PairPos()
        st.ValueFormat1, st.ValueFormat2 = f1, f2
        st.Coverage = ob.buildCoverage(first, {m: i for i, m in enumerate(names)})
        if rng.random() < 0.5:
            st.Format, st.PairSet = 1, []
            for _ in first:
                ps = ot.PairSet()
                ps.PairValueRecord = []
                for m in sorted(rng.sample(names[1:], rng.randint(1, 10)), key=names.index):
                    rec = ot.PairValueRecord()
                    rec.SecondGlyph, rec.Value1, rec.Value2 = m, value(f1) if f1 else None, value(f2) if f2 else None
                    ps.PairValueRecord.append(rec)
                ps.PairValueCount = len(ps.PairValueRecord)
                st.PairSet.append(ps)
            st.PairSetCount = len(st.PairSet)
            return st
        st.Format = 2
        n1, n2 = rng.randint(1, 4), rng.randint(1, 4)
        st.ClassDef1, st.ClassDef2 = ot.ClassDef(), ot.ClassDef()
        st.ClassDef1.classDefs = {m: rng.randrange(1, n1) for m in first if n1 > 1 and rng.random() < 0.7}
        st.ClassDef2.classDefs = {m: rng.randrange(1, n2) for m in names[1:] if n2 > 1 and rng.random() < 0.6}
        st.Class1Record, st.Class1Count, st.Class2Count = [], n1, n2
        for _ in range(n1):
            c1 = ot.Class1Record()
            c1.Class2Record = []
            for _ in range(n2):
                rec = ot.Class2Record()
                rec.Value1, rec.Value2 = value(f1) if f1 else None, value(f2) if f2 else None
                c1.Class2Record.append(rec)
            st.Class1Record.append(c1)
        return st

    lookups = []
    for _ in range(rng.randint(1, 2)):
        subs = [subtable() for _ in range(rng.randint(1, 3))]
        lk = ot.Lookup()
        lk.LookupFlag, lk.LookupType = 0, 2
        if rng.random() < 0.4:
            lk.LookupType = 9
            for i, st in enumerate(subs):
                ext = ot.ExtensionPos()
                ext.Format, ext.ExtensionLookupType, ext.ExtSubTable = 1, 2, st
                subs[i] = ext
        lk.SubTable, lk.SubTableCount = subs, len(subs)
        lookups.append(lk)
    gpos = ot.GPOS()
    gpos.Version = 0x00010000
    gpos.LookupList = ot.LookupList()
    gpos.LookupList.Lookup, gpos.LookupList.LookupCount = lookups, len(lookups)
    rec = ot.FeatureRecord()
    rec.FeatureTag, rec.Feature = "kern", ot.Feature()
    rec.Feature.FeatureParams = None
    rec.Feature.LookupListIndex, rec.Feature.LookupCount = list(range(len(lookups))), len(lookups)
    gpos.FeatureList = ot.FeatureList()
    gpos.FeatureList.FeatureRecord, gpos.FeatureList.FeatureCount = [rec], 1
    sys_ = ot.DefaultLangSys()
    sys_.LookupOrder, sys_.ReqFeatureIndex, sys_.FeatureIndex, sys_.FeatureCount = None, 0xFFFF, [0], 1
    srec = ot.ScriptRecord()
    srec.ScriptTag, srec.Script = "DFLT", ot.Script()
    srec.Script.DefaultLangSys, srec.Script.LangSysRecord, srec.Script.LangSysCount = sys_, [], 0
    gpos.ScriptList = ot.ScriptList()
    gpos.ScriptList.ScriptRecord, gpos.ScriptList.ScriptCount = [srec], 1
    fb.font["GPOS"] = newTable("GPOS")
    fb.font["GPOS"].table = gpos
    return save(fb, rng, axes, part), axes


def shape(font, axes, pairs, coords=None):
    """HarfBuzz's kern of each pair: how far it moves the first glyph's advance. Its coordinates go in `coords`."""
    import uharfbuzz as hb
    f, buf = hb.Font(hb.Face(font)), hb.Buffer()
    if axes:
        f.set_var_coords_design([v / 65536 for v in axes])
        if coords is not None:
            coords += f.get_var_coords_normalized()
    out = []
    for l, r in pairs:
        buf.reset()
        buf.add_codepoints([CHARS + l, CHARS + r])
        buf.direction, buf.script, buf.language = "ltr", "Latn", "en"
        hb.shape(f, buf, {"kern": True})
        out.append(buf.glyph_positions[0].x_advance - 500)
    return out


def table_at(font, tag):
    for i in range(struct.unpack_from(">H", font, 4)[0]):
        t, _, off, length = struct.unpack_from(">4sIII", font, 12 + 16 * i)
        if t == tag:
            return off, length
    return 0, 0


def break_it(rng, font):
    """Bytes of GDEF, or of the rows the VariationIndex tables of GPOS name, changed."""
    b = bytearray(font)
    off, length = table_at(font, b"GDEF")
    spots = [off, off + 1, off + 2, off + 3] + list(range(off + 14, off + min(length, 78)))
    if rng.random() < 0.4:
        off, length = table_at(font, b"GPOS")
        at = [i for i in range(off, off + length - 5, 2) if b[i + 4:i + 6] == b"\x80\x00"
              and (b[i] in (0, 255) and b[i + 1] in (0, 1, 2, 255) or b[i:i + 4] == b"\0\x09\0\0")]    # no Device
        spots = [i + j for i in at for j in range(4)]
    for _ in range(rng.randint(1, 3)):
        if spots:
            b[rng.choice(spots)] = rng.choice((0, 1, 2, 255, 128, rng.randrange(256)))
    return bytes(b)


class Broken(object):
    """GDEF's store read from the bytes by rekha's rules; [index] is a row's exact delta, 0 for one not there."""

    def __init__(self, font, where):
        off, length = table_at(font, b"GDEF")
        self.d, self.rows, self.scalars, self.theirs = font[off:off + length], {}, [], []
        self.shortcut = self.overrun = self.refused = self.newer = self.past = False
        self.limit = True
        try:
            self.read([v // 4 for v in where])
        except (struct.error, AssertionError):
            self.rows = {}

    def u16(self, at, n=1):
        assert at >= 0
        return struct.unpack_from(">%dH" % n, self.d, at)

    def read(self, where):
        if not any(where):
            return                              # the default place: nothing varies
        major, minor = self.u16(0, 2)
        s, = struct.unpack_from(">I", self.d, 14)
        assert major == 1 and minor >= 3 and s
        self.newer = minor > 3
        fmt, rl, n = struct.unpack_from(">HIH", self.d, s)
        axes, regions = self.u16(s + rl, 2)
        self.refused = axes != len(where)
        assert fmt == 1 and n and not self.refused and regions < 32768
        for r in range(regions):
            part, zero = 1.0, False
            for a, v in enumerate(where):
                lo, peak, hi = struct.unpack_from(">3h", self.d, s + rl + 4 + 6 * (r * axes + a))
                if lo > peak or peak > hi or (lo < 0 < hi and peak):
                    zero |= v == 0 and peak != 0
                elif peak and v != peak:
                    part *= 0 if v <= lo or v >= hi else (v - lo) / (peak - lo) if v < peak else (hi - v) / (hi - peak)
            self.shortcut |= zero
            self.scalars.append(part)
            self.theirs.append(0 if zero else part)
        rows = {}
        for k in range(n):
            o, = struct.unpack_from(">I", self.d, s + 8 + 4 * k)
            if not o:
                continue
            items, words, count = self.u16(s + o, 3)
            long, words = words >> 15, words & 0x7FFF
            use = self.u16(s + o + 6, count)
            self.refused |= any(r >= regions for r in use) or count > regions
            assert words <= count and not self.refused
            shape = ">%d%s%d%s" % (words, "hi"[long], count - words, "bh"[long])
            size, at = struct.calcsize(shape), s + o + 6 + 2 * count
            if at + items * size > len(self.d):
                self.overrun = True
                continue
            for i in range(items):
                rows[(k << 16) + i] = use, struct.unpack_from(shape, self.d, at + i * size)
        self.rows = rows

    def __getitem__(self, index):
        use, deltas = self.rows.get(index, ((), ()))
        total = 0
        for r, d in zip(use, deltas):
            total += d * self.scalars[r]
            if self.limit and abs(total) > MOST:
                self.past = True
                return 0
        return total

    def in_harfbuzz(self):
        """The same store, an axis at 0 under a region out of order there making the region 0, and with no limit."""
        other = copy.copy(self)
        other.scalars, other.limit = self.theirs, False
        return other


def say_to(bad, what):
    def say(message):
        bad.append(what)
        if len(bad) <= 12:
            print("  MISMATCH %s: %s" % (what, message))
    return say


def built_metrics():
    rng, bad = random.Random(20261224), []
    n, jobs, held = collections.Counter(), [], []
    for i in range(BUILT):
        font, axes = metric_font(rng)
        t = Tables(font)
        for where in [[]] + [place(rng, axes) for _ in range(PLACES)]:
            jobs.append((font, where, len(t.order), []))
            held.append((t, where, "metrics font %d at %s" % (i, where)))
    for (t, where, what), got in zip(held, ask(jobs)):
        say = say_to(bad, what)
        if got is None:
            say("rekha does not open it")
            continue
        metrics(t, where, got[0], n, say)
    print("metrics: %d fonts at %d places, %d glyphs, %d of them with another's metrics, %d advances out of gvar: "
          "%d mismatched" % (BUILT, len(jobs), n["glyphs"], n["another's metrics"], n["from gvar"], len(bad)))
    print("metrics: %d advance heights; %d right side bearings, %d by HVAR's map, %d by the outline"
          % (n["heights"], n["bearings"], n["by the map"], n["by the outline"]))
    print("metrics: a unit off, %d advances whose ends FreeType rounds apart and %d bearings; %d below 0"
          % (n["two roundings"], n["bearings a unit off"], n["below 0"]))
    print("metrics: %d advances at HarfBuzz's coordinates, %d at the default there, %d faults of HarfBuzz; %d places "
          "where FreeType's axes wrap"
          % (n["coordinates HarfBuzz"], n["default in HarfBuzz"], n["faults of HarfBuzz"], n["wrapped"]))
    return not bad


def built_kerning():
    rng, bad = random.Random(20261225), []
    n, jobs, held = collections.Counter(), [], []
    pairs = [(l, r) for l in range(1, 24) for r in range(1, 24)]
    for i in range(KERNED):
        font, axes = kern_font(rng)
        t = Tables(font)
        look = [gk.subtables(lk) for lk in gk.kern_lookups(t.tt["GPOS"].table)]
        for where in [[0] * len(axes)] + [place(rng, axes) for _ in range(PLACES)]:
            jobs.append((font, where, len(t.order), pairs))
            held.append((t, look, where, "kern font %d at %s" % (i, where)))
    for (t, look, where, what), got in zip(held, ask(jobs)):
        say = say_to(bad, what)
        if got is None:
            say("rekha does not open it")
            continue
        coords = []
        kerning(t, look, pairs, where, got[1], n, say, shape(t.data, where, pairs, coords), coords)
    print("kerning: %d fonts at %d places, %d pairs, %d kerned, %d moved by the axes: %d mismatched"
          % (KERNED, len(jobs), n["pairs"], n["kerned"], n["moved"], len(bad)))
    print("kerning: %d pairs at HarfBuzz's coordinates; next to a half, %d the other way in fontTools"
          % (n["coordinates HarfBuzz"], n["halves fontTools"]))
    return not bad


def built_broken():
    rng, bad = random.Random(20261226), []
    n, jobs = collections.Counter(), []
    some = [(l, r) for l in range(1, 24, 2) for r in range(1, 24, 3)]
    fonts = [kern_font(rng, 0) for _ in range(60)]
    for i in range(BROKEN):
        font, axes = fonts[i % len(fonts)]
        jobs.append((break_it(rng, font), place(rng, axes), 24, some))
    for i, ((font, where, _, _), got) in enumerate(zip(jobs, ask(jobs))):
        say = say_to(bad, "broken font %d at %s" % (i, where))
        if got is None:
            say("rekha does not open it")
            continue
        t, store = Tables(font), Broken(font, where)
        look = [gk.subtables(lk) for lk in gk.kern_lookups(t.tt["GPOS"].table)]
        for q, (varied, default), s in zip(some, got[1], shape(font, where, some)):
            store.past = False
            vals = kerned(look, t.order[q[0]], t.order[q[1]], store)
            want, ties = sum(v + up(d) for v, d in vals), sum(near(d, EXACT) for _, d in vals)
            n["pairs"] += 1
            n["moved"] += varied != default
            if abs(varied - want) > ties or default != sum(v for v, _ in vals):
                say("pair %s: rekha %d (%d at the default), by its rules %d" % (q, varied, default, want))
            if abs(varied - s) > ties:
                if store.overrun and s == default:
                    n["overrun"] += 1
                elif store.refused and varied == default:
                    n["refused"] += 1
                elif store.newer and s == default:
                    n["newer"] += 1
                elif store.shortcut or store.past:
                    theirs = kerned(look, t.order[q[0]], t.order[q[1]], store.in_harfbuzz())
                    ties = sum(near(d, EXACT) + abs(d) / (1 << 22) for _, d in theirs)      # its floats have 24 bits
                    if abs(s - sum(v + up(d) for v, d in theirs)) <= ties:
                        n["past" if store.past else "shortcut"] += 1
                    else:
                        say("pair %s: rekha %d, HarfBuzz %d, not %s" % (q, varied, s, theirs))
                else:
                    say("pair %s: rekha %d, HarfBuzz %d" % (q, varied, s))
    print("broken: %d fonts, %d pairs, %d moved by the axes: %d mismatched"
          % (BROKEN, n["pairs"], n["moved"], len(bad)))
    print("broken: otherwise in HarfBuzz, %d pairs for an axis at 0 under a region out of order, %d for rows past "
          "the table, %d for a store over other axes or regions, %d for a newer minor, %d for a delta past 2^20"
          % (n["shortcut"], n["overrun"], n["refused"], n["newer"], n["past"]))
    return not bad


# ---------------------------------------------------------------- real fonts
def without(data, tag):
    """The font with one table's directory entry renamed: every reader then finds none."""
    b = bytearray(data)
    for i in range(struct.unpack_from(">H", b, 4)[0]):
        if b[12 + 16 * i:16 + 16 * i] == tag:
            b[12 + 16 * i:16 + 16 * i] = tag[:3] + b"~"
    return bytes(b)


def installed(path):
    """One font: (its name, what it counted, what its kerns counted, how many mismatches)."""
    n, k, bad = collections.Counter(), collections.Counter(), []
    data, name = open(path, "rb").read(), os.path.basename(path)
    cuts = [data]
    if table_at(data, b"fvar")[0] and table_at(data, b"HVAR")[0] and table_at(data, b"glyf")[0]:
        cuts.append(without(data, b"HVAR"))
    jobs, held = [], []
    for cut in cuts:
        t = Tables(cut)
        look, pairs = [], []
        if t.axes and "GPOS" in t.tt and cut is data:
            look = [gk.subtables(lk) for lk in gk.kern_lookups(t.tt["GPOS"].table)]
            firsts = sorted({m for s in look for st in s if st for m in st.Coverage.glyphs}, key=t.gid.get)
            pick = sorted(t.gid[m] for m in random.Random(name).sample(firsts, min(60, len(firsts))))
            pairs = [(l, r) for l in pick for r in pick]
        for where in [[]] + od.locations(path, 0):
            if cut is not data and not where:
                continue
            jobs.append((cut, where, len(t.order), pairs if where else []))
            held.append((t, look, where, "%s%s at %s" % (name, "" if cut is data else " without HVAR",
                                                         ["%.6g" % (v / 65536) for v in where])))
    for (t, look, where, what), job, got in zip(held, jobs, ask(jobs)):
        say = say_to(bad, what)
        if got is None:
            say("rekha does not open it")
            continue
        n["places"] += 1
        metrics(t, where, got[0], n, say)
        if job[3]:
            kerning(t, look, job[3], where, got[1], k, say)
    return n, k, len(bad)


def directory(where):
    paths = [p for p in sorted(glob.glob(os.path.join(where, "**", "*.[to]t[fc]"), recursive=True))
             if open(p, "rb").read(4) != b"ttcf"]
    n, k, bad = collections.Counter(), collections.Counter(), 0
    with ProcessPoolExecutor(od.JOBS) as ex:
        for one, kerns, wrong in ex.map(installed, paths):
            n.update(one)
            k.update(kerns)
            bad += wrong
    print("%d fonts at %d places, %d glyphs, %d of them with another's metrics, %d advances out of gvar: %d mismatched"
          % (len(paths), n["places"], n["glyphs"], n["another's metrics"], n["from gvar"], bad))
    print("a unit off, %d advances whose ends FreeType rounds apart and %d at HarfBuzz's coordinates; %d bearings; "
          "%d faults of HarfBuzz; %d outlines past %d points"
          % (n["two roundings"], n["coordinates HarfBuzz"], n["bearings a unit off"], n["faults of HarfBuzz"],
             n["too many points"], POINTS))
    print("FreeType wraps %d advances below 0, %d moved by 32768 or more, and the axes at %d places"
          % (n["below 0"], n["past 32768"], n["wrapped"]))
    print("kerning: %d pairs, %d kerned, %d moved by the axes, %d the other way next to a half in fontTools"
          % (k["pairs"], k["kerned"], k["moved"], k["halves fontTools"]))
    return paths and not bad


def quoted(part):
    """One part's answer and all it printed: the parts run at once and print in turn."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ok = part()
    return ok, out.getvalue()


def built():
    with ProcessPoolExecutor(3) as ex:
        said = list(ex.map(quoted, (built_metrics, built_kerning, built_broken)))
    print("".join(s for _, s in said), end="")
    return all(ok for ok, _ in said)


def main(argv):
    try:
        import uharfbuzz as hb
    except ImportError:
        sys.exit("resolved_diff: needs uharfbuzz (scripts/requirements-differentials.txt)")
    print("FreeType %s, HarfBuzz %s" % (ftshim.version_string(), hb.version_string()))
    build()
    ok = directory(argv[1]) if len(argv) > 1 else built()
    print("resolved_diff: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

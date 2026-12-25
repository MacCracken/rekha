#!/usr/bin/env python3
"""avar2_diff.py — where `avar` puts the axes, its variation store included, against FreeType, HarfBuzz and
fontTools (rekha 1.3.1).

    python3 scripts/avar2_diff.py              # fonts built here
    python3 scripts/avar2_diff.py <directory>  # the fonts there; needs FreeType 2.14.x and uharfbuzz, as both do

rekha_var_coord of every axis, after rekha_var_set_axis on each and after rekha_var_set_instance. avar 2.0 adds to
what its segment maps give one delta for each axis, out of a store read at that place, so one axis moves others.

  FreeType   16.16 all the way, as rekha: every coordinate must be the same number, but for two things. ⚠ 2.14.3 casts
             a delta's sum to 32 bits before it shifts it (ft_round_and_shift16), so a delta of 2.0 or more wraps:
             FreeType's must be the wrapped number and rekha's the one that does not wrap. And a 2.0 table with no
             segment map is none to it: its axes must be as if there were no avar. Both are counted.
  HarfBuzz   14 bits and 32-bit floats. Its number is worked out here from the same tables with its own arithmetic
             and must be exactly that, and how far rekha's, in 14 bits, is from it is counted. ⚠ It takes a region to
             be off wherever an axis it has a peak on is at 0, also a region across 0 or out of order, which the
             format, FreeType and fontTools have leave that axis alone: such an axis is counted apart.
  fontTools  64-bit floats, in 14 bits at the end: its number must be the exact one rounded, a tie either way. An axis
             past the end of the index map does not move there; the format's text gives it the map's last entry.
  broken     bytes of the table's head, its map or its store changed, or its end cut off. Table, below, has what each
             of the three does with such a table: rekha's rules, a second time, and what FreeType goes on with when a
             part of a store or a map would not load. Each must answer exactly that, and how often they differ from
             rekha is counted.

⚠ Not built: a segment map without the ends the format requires, or whose places repeat or fall. How each is read is
on record in docs/development/roadmap.md, and programs/parts_test.cyr has it.
⛔ Builds a throwaway Cyrius program under build/ (gitignored). Run from the repo root.
"""
import collections
import contextlib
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
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftshim  # noqa: E402
import outline_diff as od  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "build")
SOUND, BROKEN, PLACES = 800, 3000, 4
MOST = 1 << 20                          # REKHA_VAR_MAXDELTA, 64.0 here: a row that moves an axis further does not
ONE = 65536

# Reads "job" in its working directory: per font its length and bytes and a count of places, each a value for every
# axis, all u32 but the values, i32. Writes i32 to "out": the axis count and the instance count, then every axis's
# coordinate at each instance, then at each place, the axes set in turn from the last at every second place.
DUMPER = r'''include "programs/prelude.cyr"

var g_out = 0;
var g_at = 0;

fn put(v): i64 {
    store32(g_out + g_at, v);
    g_at = g_at + 4;
    return 0;
}

fn u32(p): i64 { return load32(p) & 0xFFFFFFFF; }

fn coords(f): i64 {
    var i = 0;
    while (i < rekha_var_axis_count(f)) {
        put(rekha_var_coord(f, i));
        i = i + 1;
    }
    return 0;
}

fn main(): i64 {
    alloc_init();
    var cap = 268435456;
    var buf = alloc(cap);
    g_out = alloc(cap);
    var n = file_read_all("job", buf, cap);
    var p = 0;
    while (p < n) {
        var len = u32(buf + p);
        var f = rekha_font_open(buf + p + 4, len);
        p = p + 4 + len;
        var axes = u32(buf + p);
        var places = u32(buf + p + 4);
        p = p + 8;
        put(rekha_var_axis_count(f));
        put(rekha_var_instance_count(f));
        var i = 0;
        while (i < rekha_var_instance_count(f)) {
            if (rekha_var_set_instance(f, i) == 0) { return 2; }
            coords(f);
            i = i + 1;
        }
        i = 0;
        while (i < places) {
            var k = 0;
            while (k < axes) {
                var a = k;
                if ((i & 1) != 0) { a = axes - 1 - k; }
                var v = u32(buf + p + a * 4);
                if (v > 0x7FFFFFFF) { v = v - 0x100000000; }
                if (rekha_var_set_axis(f, a, v) == 0 && rekha_var_axis_count(f) > 0) { return 3; }
                k = k + 1;
            }
            coords(f);
            p = p + axes * 4;
            i = i + 1;
        }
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
    with open(os.path.join(OUT, "_avar2_dump.cyr"), "w") as fh:
        fh.write(DUMPER)
    subprocess.run(["cyrius", "build", "build/_avar2_dump.cyr", "build/_avar2_dump"], cwd=REPO, check=True,
                   stdout=subprocess.DEVNULL)


def ask(jobs):
    """[(font bytes, axis count, [axis values])] -> per job (coordinates at each instance, at each place), or None."""
    with tempfile.TemporaryDirectory(prefix="avar2_diff.") as d:
        with open(os.path.join(d, "job"), "wb") as fh:
            for font, axes, places in jobs:
                fh.write(struct.pack("<I", len(font)) + font + struct.pack("<II", axes, len(places)))
                for where in places:
                    fh.write(struct.pack("<%di" % axes, *where))
        subprocess.run([os.path.join(OUT, "_avar2_dump")], cwd=d, check=True)
        raw = open(os.path.join(d, "out"), "rb").read()
    v, at, res = struct.unpack("<%di" % (len(raw) // 4), raw), 0, []
    for _, axes, places in jobs:
        n, named = v[at:at + 2]
        at += 2
        rows = [list(v[at + n * i:at + n * i + n]) for i in range(named + len(places))]
        at += n * len(rows)
        res.append((rows[:named], rows[named:]) if n == axes else None)
    assert at == len(v), "the dumper wrote %d numbers and %d were read" % (len(v), at)
    return res


# ---------------------------------------------------------------- each library's arithmetic
def muldiv(a, b, c):
    """FT_MulDiv: a * b / c, halves away from 0."""
    q = (abs(a) * abs(b) + abs(c) // 2) // abs(c) if c else 0x7FFFFFFF
    return -q if (a < 0) ^ (b < 0) ^ (c < 0) else q


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def roundf(x):
    """HarfBuzz's own, halves up."""
    return math.floor(x + 0.5)


def up(x):
    return math.floor(x + Fraction(1, 2))


def tie(x):
    return abs(x - math.floor(x) - Fraction(1, 2)) < Fraction(1, 10 ** 6)


def clamp(v, one):
    return max(-one, min(one, v))


def normal(axis, v, div):
    """A user value on [-1, 1], `div` being the library's division."""
    lo, mid, hi = axis
    if lo > mid or mid > hi:
        return 0
    v = max(lo, min(hi, v))
    return 0 if v == mid else -div(mid - v, mid - lo) if v < mid else div(v - mid, hi - mid)


def strode(pairs, v):
    """FreeType's walk of a segment map, which asks nothing of its places."""
    for (a, b), (c, d) in zip(pairs, pairs[1:]):
        if v < c:
            return muldiv(v - a, d - b, c - a) + b
    return v


def walked(pairs, v):
    """rekha's: a map ends where its places decrease, and moves nothing outside its own."""
    if len(pairs) < 2:
        return v
    for i in range(1, len(pairs)):
        if pairs[i][0] < pairs[i - 1][0]:
            pairs = pairs[:i]
            break
    on = [b for a, b in pairs if a == v]
    if on or not pairs[0][0] < v < pairs[-1][0]:
        return on[-1] if on else v
    return strode(pairs, v)


def mapped(pairs, x):
    """HarfBuzz's map_float, with what it does for maps without the ends the format requires."""
    pairs = [(a / 16384, b / 16384) for a, b in pairs]
    if len(pairs) < 2:
        return f32(f32(x - pairs[0][0]) + pairs[0][1]) if pairs else x
    first = pairs[0] == (-1, -1) and pairs[1][0] == -1
    pairs = pairs[first:len(pairs) - (pairs[-1] == (1, 1) and pairs[-2][0] == 1)]
    same = [i for i, (a, _) in enumerate(pairs) if a == x]
    if same:
        same = [b for a, b in pairs[same[0]:][:next((k for k, (a, _) in enumerate(pairs[same[0]:]) if a != x), None)]]
        if len(same) == 3:
            return same[1]
        return same[-1] if x < 0 else same[0] if x > 0 or abs(same[0]) < abs(same[-1]) else same[-1]
    after = next((i for i, (a, _) in enumerate(pairs) if x < a), len(pairs))
    if after in (0, len(pairs)):
        a, b = pairs[min(after, len(pairs) - 1)]
        return f32(f32(x - a) + b)
    (a, b), (c, d) = pairs[after - 1:after + 1]
    return f32(b + f32(f32(f32(d - b) * f32(x - a)) / f32(c - a)))


def tent(v, lo, peak, hi):
    """One axis of a region: None when it leaves the region alone, 0 or the two numbers of its fraction."""
    if peak == 0 or lo > peak or peak > hi or (lo < 0 < hi) or v == peak:
        return None
    if v <= lo or v >= hi:
        return 0
    return (v - lo, peak - lo) if v < peak else (hi - v, hi - peak)


class Table(object):
    """An avar's bytes as one library reads them, `who` being rekha, FreeType or HarfBuzz: .maps, a segment map for
    each axis or None; .store, None or (region list, {outer: (region indexes, rows)}); .index, axis -> (outer, inner).
    ⚠ FreeType reads a store and a map to the end of the FILE, so `data` is that for it, and `size` the table's."""

    def __init__(self, data, axes, who, size=None):
        self.d, self.n, self.who, self.size = data, axes, who, size or len(data)
        self.maps, self.store, self.index, self.entered = [None] * axes, None, lambda i: (0, i), axes
        self.off_at_0 = who == "HarfBuzz"           # its regions are off where an axis they have a peak on is at 0
        try:
            getattr(self, who)()
        except (struct.error, AssertionError):
            pass

    def get(self, shape, at):
        assert at >= 0
        return struct.unpack_from(">" + shape, self.d, at)

    def segments(self, count):
        """The maps in the table, and where they end."""
        p, maps = 8, []
        for _ in range(count):
            pairs, = self.get("H", p)
            flat = self.get("%dh" % (2 * pairs), p + 2)
            maps.append(list(zip(flat[::2], flat[1::2])))
            p += 2 + 4 * pairs
        return maps, p

    def regions(self, at):
        axes, count = self.get("2H", at)
        flat = self.get("%dh" % (3 * axes * count), at + 4)
        return [[flat[3 * (r * axes + a):][:3] for a in range(axes)] for r in range(count)], axes, count

    def subtable(self, at):
        """(item count, region indexes, where its rows are, a row's shape)."""
        items, words, count = self.get("3H", at)
        long, words = words >> 15, words & 0x7FFF
        use = self.get("%dH" % count, at + 6)
        shape = "%d%s%d%s" % (words, "hi"[long], max(0, count - words), "bh"[long])
        return items, words, use, at + 6 + 2 * count, shape

    def rows(self, items, at, shape):
        size = struct.calcsize(">" + shape)
        assert at + items * size <= len(self.d)
        return [self.get(shape, at + i * size) for i in range(items)]

    def entries(self, at, count, form):
        size, bits = (form >> 4 & 3) + 1, (form & 15) + 1
        assert at + count * size <= len(self.d)
        for i in range(count):
            v = int.from_bytes(self.d[at + i * size:at + (i + 1) * size], "big")
            yield v >> bits, v & (1 << bits) - 1, v

    def rekha(self):
        major, _, maps = self.get("HHI", 0)
        assert major in (1, 2) and (maps == self.n or (major == 2 and maps == 0))
        p = 8
        for i in range(maps):                   # each stands on its own, whatever comes of a later one
            pairs, = self.get("H", p)
            if p + 2 + 4 * pairs <= len(self.d):
                flat = self.get("%dh" % (2 * pairs), p + 2)
                self.maps[i] = list(zip(flat[::2], flat[1::2]))
            p += 2 + 4 * pairs
        if major == 1:
            return
        index, s = self.get("2I", p)
        assert s
        fmt, rl, n = self.get("HIH", s)
        regions, axes, count = self.regions(s + rl)
        assert fmt == 1 and count < 32768 and axes == self.n and n
        held = {}
        for k, off in enumerate(self.get("%dI" % n, s + 8)):
            if off:
                items, words, use, at, shape = self.subtable(s + off)
                assert words <= len(use) <= count and all(r < count for r in use)
                try:
                    held[k] = use, self.rows(items, at, shape)
                except AssertionError:
                    pass
        if index:
            form, entry, count = self.get("BBH", index)
            at = index + 4
            assert form in (0, 1) and not entry & 0xC0
            if form == 1:
                count, = self.get("I", index + 2)
                at += 2
            read = list(self.entries(at, count, entry))
            assert all(outer < n or v == 0xFFFFFFFF for outer, _, v in read)
            if read:
                self.index, self.entered = lambda i: read[min(i, len(read) - 1)][:2], len(read)
        self.store = regions, held

    def FreeType(self):
        version, maps = self.get("2I", 0)
        assert version in (0x10000, 0x20000) and maps == self.n
        p, maps = 8, []

        def read(shape):                        # the next number in the table, or 0 past its end
            nonlocal p
            at, p = p, p + struct.calcsize(shape)
            return self.get(shape, at)[0] if p <= self.size else 0

        for _ in range(self.n):
            pairs = read("H")
            assert pairs * 4 <= self.size
            maps.append([(read("h"), read("h")) for _ in range(pairs)])
        self.maps = maps
        if version == 0x10000:
            return
        index, s = read("I"), read("I")

        def there(at, count):                   # a frame, or a read, of so many bytes
            assert at < len(self.d) and at + count <= len(self.d)

        def store():
            fmt, rl, n = self.get("HIH", s)
            assert fmt == 1 and n
            offsets = self.get("%dI" % n, s + 8)
            axes, count = self.get("2H", s + rl)
            assert axes == self.n and count < 32768
            there(s + rl + 4, count * axes * 6)
            held = {}
            self.store = self.regions(s + rl)[0], held              # what was read before a fault is used
            for k, off in enumerate(offsets):                       # a NULL one is read as if the store were there
                items, words, use, at, shape = self.subtable(s + off)
                assert words <= len(use) <= count
                there(s + off + 6, 2 * len(use))
                assert all(r < count for r in use)
                there(at, items * struct.calcsize(">" + shape))
                held[k] = use, self.rows(items, at, shape)

        if s:
            store()
        if not index:
            return
        form, entry = self.get("2B", index)
        assert form in (0, 1)
        count, = self.get("HI"[form], index + 2)
        at, width = index + (4, 6)[form], (entry >> 4 & 3) + 1
        assert not entry & 0xC0 and count * width <= self.size
        if not count:
            return
        rows = [(0, 0)] * count                                     # and so is what was read of a map
        self.index = lambda i: rows[min(i, count - 1)]
        there(at, count * width)
        held = self.store[1] if self.store else {}
        for i, (outer, inner, v) in enumerate(self.entries(at, count, entry)):
            if v == 0xFFFFFFFF:
                rows[i] = 0xFFFF, 0xFFFF
                continue
            assert outer in held
            rows[i] = outer, 0
            assert inner < len(held[outer][1])
            rows[i] = outer, inner

    def HarfBuzz(self):
        """15.0.0, which reads all of a table or, with any part of it out of place, none."""
        major, _, _, count = self.get("4H", 0)
        assert major in (1, 2)
        maps, p = self.segments(count)
        index, s = self.get("2I", p) if major == 2 else (0, 0)
        read, store = [], None
        if index:
            form, = self.get("B", index)
            if form < 2:                                            # of any other it reads no more, and has no map
                entry, count = self.get(("BH", "BI")[form], index + 1)
                read = [q[:2] for q in self.entries(index + (4, 6)[form], count, entry)]
        if s:
            fmt, rl, n = self.get("HIH", s)
            assert fmt == 1
            store = self.regions(s + rl)[0] if rl else [], {}
            for k, off in enumerate(self.get("%dI" % n, s + 8)):
                if off:
                    items, words, use, at, shape = self.subtable(s + off)
                    assert words <= len(use)
                    store[1][k] = use, self.rows(items, at, shape)
        self.maps, self.store = (maps + self.maps)[:self.n], store
        if read:
            self.index = lambda i: (read[min(i, len(read) - 1)][0] & 0xFFFF, read[min(i, len(read) - 1)][1])

    def row(self, i):
        """Axis i's (region, delta) pairs."""
        outer, inner = self.index(i)
        if self.store is None or outer not in self.store[1]:
            return ()
        use, rows = self.store[1][outer]
        return tuple(zip(use, rows[inner])) if inner < len(rows) else ()

    def scalars(self, where, one, times):
        """Every region's scalar at `where`; an axis the font does not have is at 0."""
        out, scale = [], 1 if self.who == "HarfBuzz" else ONE // 16384
        for region in self.store[0] if self.store else ():
            s = one
            for a, (lo, peak, hi) in enumerate(region):
                v = where[a] if a < len(where) else 0
                if self.off_at_0 and v == 0 and peak:
                    s = 0
                    break
                part = tent(v, lo * scale, peak * scale, hi * scale)
                if part is not None:
                    s = times(s, *part) if part else 0
                if not s:
                    break
            out.append(s)
        return out

    def place16(self, axes, values):
        """rekha's and FreeType's coordinates, and the axes whose deltas wrapped."""
        mid = []
        for i, (axis, v) in enumerate(zip(axes, values)):
            walk = walked if self.who == "rekha" else strode
            pairs = [(4 * a, 4 * b) for a, b in self.maps[i] or ()]
            mid.append(walk(pairs, normal(axis, v, lambda a, b: muldiv(a, ONE, b))))
        s, out, wrapped = self.scalars(mid, ONE, muldiv), [], []
        for i, v in enumerate(mid):
            total, refused = 0, False
            for r, d in self.row(i):
                total += s[r] * d
                refused |= abs(total) > MOST * ONE
            delta = total + 0x8000 >> 16
            if self.who == "FreeType":
                wrap = (total + 0x8000 + (1 << 31)) % (1 << 32) - (1 << 31) >> 16
                wrapped += [i] * (wrap != delta)
                delta = wrap
            elif refused or abs(delta) > MOST:
                delta = 0
            out.append(v if self.store is None and self.who == "FreeType" else clamp(v + 4 * delta, ONE))
        return out, wrapped

    def place14(self, axes, values):
        """HarfBuzz's coordinates, every step in its 32-bit floats."""
        mid = []
        for i, (axis, v) in enumerate(zip(axes, values)):
            lo, middle, hi = [f32(q / ONE) for q in axis]
            v = roundf(f32(normal((min(lo, middle), middle, max(hi, middle)), f32(v / ONE),
                                  lambda a, b: f32(f32(a) / f32(b))) * ONE))
            mid.append(roundf(f32(mapped(self.maps[i] or [], f32(v / ONE)) * ONE)))
        if self.d[:2] != b"\0\2":            # it does not hold a 1.0's place to 1.0, wherever its map goes
            return [v + 2 >> 2 for v in mid]
        s = self.scalars([roundf(v / 4) for v in mid], 1.0, lambda s, a, b: f32(s * f32(a / b)))
        out = []
        for i, v in enumerate(mid):
            total = 0.0
            for r, d in self.row(i):
                if r < len(s) and s[r]:
                    total = f32(total + f32(s[r] * f32(d)))
            out.append(clamp(v + roundf(max(-131072.0, min(131072.0, f32(total * 4)))), ONE) + 2 >> 2)
        return out

    def exactly(self, axes, values):
        """The coordinates in 14 bits with nothing rounded before its time; None where a tie decides. ⚠ An axis past
        the map's end does not move, as in fontTools."""
        mid = []
        for i, (axis, v) in enumerate(zip(axes, values)):
            v, pairs = normal(axis, v, Fraction), [(Fraction(*a), Fraction(*b)) for a, b in
                                                   [((a, 16384), (b, 16384)) for a, b in self.maps[i] or ()]]
            for (a, b), (c, d) in zip(pairs, pairs[1:]):
                if v < c:
                    v = b + (d - b) * (v - a) / (c - a)
                    break
            mid.append(v)
        s = self.scalars([v * ONE for v in mid], Fraction(1), lambda s, a, b: s * Fraction(a) / b)
        out = []
        for i, v in enumerate(mid):
            total = sum((s[r] * d for r, d in self.row(i)), Fraction(0)) if i < self.entered else 0
            out.append(None if tie(v * 16384) or tie(total) else clamp(up(v * 16384) + up(total), 16384))
        return out


# ---------------------------------------------------------------- the comparison at one place
def in_harfbuzz(face, values):
    import uharfbuzz as hb
    f = hb.Font(face)
    f.set_var_coords_design([v / ONE for v in values])
    return [round(c * 16384) for c in f.get_var_coords_normalized()]


def table_at(font, tag, rest=False):
    """A table's bytes, or the font's from there to its end."""
    for i in range(struct.unpack_from(">H", font, 4)[0]):
        t, _, off, length = struct.unpack_from(">4sIII", font, 12 + 16 * i)
        if t == tag:
            return font[off:] if rest else font[off:off + length]
    return b""


def axes_of(fvar):
    at, _, n, size = struct.unpack_from(">4H", fvar, 4)
    return [struct.unpack_from(">3i", fvar, at + i * size + 4) for i in range(n)]


class Font(object):
    """One font in all four."""

    def __init__(self, data, sound=True):
        import uharfbuzz as hb
        self.data, self.avar, fvar = data, table_at(data, b"avar"), table_at(data, b"fvar")
        at, _, n, size, named, wide = struct.unpack_from(">6H", fvar, 4)
        self.axes = axes_of(fvar)
        self.named = [struct.unpack_from(">%di" % n, fvar, at + n * size + i * wide + 4) for i in range(named)]
        self.rekha, self.harfbuzz = Table(self.avar, n, "rekha"), Table(self.avar, n, "HarfBuzz")
        self.freetype = Table(table_at(data, b"avar", True), n, "FreeType", len(self.avar))
        self.ft, self.hb, self.tt = ftshim.load_face(data), hb.Face(data), None
        self.bare = self.avar[:8] == b"\0\2\0\0\0\0\0\0"      # with no segment map, which FreeType does not read
        self.sound = sound and not self.bare
        if sound:
            from fontTools.ttLib import TTFont
            self.tt = TTFont(io.BytesIO(data), lazy=True)

    def fonttools(self, values):
        tags = [a.axisTag for a in self.tt["fvar"].axes]
        where = self.tt.normalizeLocation(dict(zip(tags, [v / ONE for v in values])))
        return [round(where.get(t, 0) * 16384) for t in tags]


def unlike(a, b):
    """Where two rows of coordinates differ."""
    return ", ".join("axis %d %s not %s" % (i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y)


def compare(f, values, got, n, say):
    """rekha's coordinates `got` at one place, in all four."""
    n["axes"] += len(got)
    shaper = in_harfbuzz(f.hb, values)
    want, _ = f.rekha.place16(f.axes, values)
    if got != want:
        say("rekha by its rules: " + unlike(got, want))
    want, wrapped = f.freetype.place16(f.axes, values)
    n["wrapped"] += len(wrapped)
    try:
        ftshim.set_axes(f.ft, values)
        theirs = ftshim.blend_axes(f.ft, len(values))
    except ftshim.FTError:                      # a map cut short had it divide by 0, and it takes no such place
        n["refused by FreeType"] += 1
        theirs = want
        if max(map(abs, want)) <= ONE or f.sound:
            say("FreeType refuses the place")
    else:
        if max(map(abs, want)) > ONE:
            say("FreeType takes the place %s" % want)
    if theirs != want:
        say("FreeType by its rules: " + unlike(theirs, want))
    apart = [i for i, (a, b) in enumerate(zip(got, theirs)) if a != b]
    if f.sound and set(apart) - set(wrapped):
        say("rekha and FreeType: " + unlike(got, theirs))
    n["otherwise in FreeType"] += len(apart)
    want = f.harfbuzz.place14(f.axes, values)
    if shaper != want:
        say("HarfBuzz by its rules: " + unlike(shaper, want))
    far = [abs((a + 2 >> 2) - b) for a, b in zip(got, shaper)]
    n["otherwise in HarfBuzz"] += sum(d > 0 for d in far)
    f.harfbuzz.off_at_0 = False
    ours = f.harfbuzz.place14(f.axes, values)       # by the format's rule for a region across 0 or out of order
    f.harfbuzz.off_at_0 = True
    n["off at 0"] += sum(a != b for a, b in zip(ours, shaper))
    n["the furthest"] = max([n["the furthest"]] + [d for d, a, b in zip(far, ours, shaper) if a == b])
    n["moved by the store"] += sum(a != b for a, b in zip(got, f.alone(values)))
    if f.tt is not None:
        exact, floats = f.rekha.exactly(f.axes, values), f.fonttools(values)
        n["past the map"] += max(0, len(got) - f.rekha.entered)
        n["ties"] += exact.count(None)
        if any(a is not None and a != b for a, b in zip(exact, floats)):
            say("fontTools and exactly: " + unlike(floats, exact))


def alone(f, values):
    """Where the segment maps alone put the axes."""
    bare = Table(f.avar, len(f.axes), "rekha")
    bare.store = None
    return bare.place16(f.axes, values)[0]


Font.alone = alone


def set_axes(face, data, values, read={}):
    """FreeType's face of `data` at user values, for the other comparisons; whether an axis's delta wrapped there. If
    so its axes are first held to the wrapped numbers, and then put where they belong. (Not in a collection.)"""
    two = data[:4] != b"ttcf" and table_at(data, b"avar")[:2] == b"\0\2"
    if not two:
        ftshim.set_axes(face, values)
        return False
    if read.get("data") is not data:
        avar, axes = table_at(data, b"avar"), axes_of(table_at(data, b"fvar"))
        read.update(data=data, axes=axes, rekha=Table(avar, len(axes), "rekha"),
                    freetype=Table(table_at(data, b"avar", True), len(axes), "FreeType", len(avar)))
    # ⚠ it does nothing for the values it was last given, wherever it has been put since: so to an end first
    ftshim.put_axes(face, [ONE * (v <= mid) for v, (_, mid, _) in zip(values, read["axes"])])
    ftshim.set_axes(face, values)
    want, wrapped = read["freetype"].place16(read["axes"], values)
    if wrapped:
        assert ftshim.blend_axes(face, len(values)) == want, "FreeType's wrapped axes are not %s" % want
        ftshim.put_axes(face, read["rekha"].place16(read["axes"], values)[0])
    return bool(wrapped)


# ---------------------------------------------------------------- the built fonts
def packed(tables):
    """An sfnt of these tables; the last one ends the file."""
    tags, at, head, body = sorted(tables), 12 + 16 * len(tables), b"", b""
    for tag in list(tables):
        body += b"\0" * (-len(body) % 4)
        tables[tag] = at + len(body), tables[tag]
        body += tables[tag][1]
    for tag in tags:
        head += struct.pack(">4sIII", tag, 0, tables[tag][0], len(tables[tag][1]))
    return struct.pack(">I4H", 0x10000, len(tags), 0, 0, 0) + head + body


def shell():
    """The tables no axis touches: a font of one blank glyph."""
    head = struct.pack(">IIIIHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 0, 1000, 0, 0, 0, 0, 0, 0, 0, 8, 2, 0, 0)
    hhea = struct.pack(">I3hH11hH", 0x10000, 800, -200, 0, 500, 0, 0, 500, 1, 0, 0, 0, 0, 0, 0, 0, 1)
    cmap = struct.pack(">4HI12H", 0, 1, 3, 1, 12, 4, 24, 0, 2, 2, 0, 0, 0xFFFF, 0, 0xFFFF, 1, 0)
    return {b"cmap": cmap, b"head": head, b"hhea": hhea, b"hmtx": struct.pack(">Hh", 500, 0), b"loca": b"\0" * 4,
            b"glyf": b"\0", b"maxp": struct.pack(">IH", 0x10000, 1) + b"\0" * 26,
            b"post": struct.pack(">II", 0x30000, 0) + b"\0" * 24,
            b"name": struct.pack(">3H", 0, 0, 6), b"OS/2": struct.pack(">H", 4) + b"\0" * 94}


def segment_map(rng, store):
    """No map, one that changes nothing, or one with one to four more places; its ends stay. Before a store they may go
    past 1.0 now and then: without one, FreeType then refuses the place and rekha holds it there."""
    if rng.random() < 0.3:
        return []
    if store and rng.random() < 0.1:
        return ([(-16384, -16384)] + [(a, rng.randint(-32768, 32767)) for a in
                sorted(rng.sample(range(-16383, 16384), rng.randint(1, 4)))] + [(16384, 16384)])
    cut = lambda k: sorted(rng.sample(range(1, 16384), k))             # noqa: E731
    lo, hi = rng.choice((0, 0, 1, 2)), rng.choice((0, 0, 1, 2))
    return ([(-16384, -16384)] + [(-a, -b) for a, b in zip(cut(lo)[::-1], cut(lo)[::-1])] + [(0, 0)]
            + list(zip(cut(hi), cut(hi))) + [(16384, 16384)])


def region(rng, n):
    """A tent on one to four axes, or once in a while on none, which is on everywhere. One in eight is none: it goes
    across 0, is out of order, or has two or three corners in one place, and each rule says what that means."""
    out = [(0, 0, 0)] * n
    if rng.random() < 0.06:
        return out
    for a in rng.sample(range(n), rng.randint(1, min(n, 4))):
        lo, peak, hi = sorted(rng.sample(range(0, 16385), 3))
        if rng.random() < 0.6:
            lo, peak, hi = rng.choice(((0, 16384, 16384), (0, peak, 16384), (lo, 16384, 16384), (0, peak, peak)))
        out[a] = (lo, peak, hi) if rng.random() < 0.5 else (-hi, -peak, -lo)
        if rng.random() < 0.12:
            some = [rng.choice((rng.randint(-16384, 16384), -32768, -16384, 0, 16384, 32767)) for _ in range(3)]
            out[a] = tuple(rng.choice((some, sorted(some), [some[0] & 0x3FFF] * 2 + [16384], [some[0]] * 3)))
    return out


def delta(rng, long):
    """Mostly within 1.0, sometimes a little, or more than there is room for."""
    most = rng.choice((100, 4000, 16384, 16384, 32767, 80000 if long else 32767))
    return rng.randint(-most, most)


def avar_of(rng, n, large=False):
    """An avar 2.0, now and then a 1.0, and where the bytes that say how to read its store are."""
    bare = rng.random() < 0.15                                          # 2.0 may have no segment map at all
    major = 1 if rng.random() < 0.05 else 2
    null = rng.random() < 0.04                                          # or no store
    maps = [segment_map(rng, major == 2 and not null) for _ in range(n)]
    d = struct.pack(">4H", major, 0, 0, 0 if bare and major == 2 else n)
    for pairs in [] if bare and major == 2 else maps:
        d += struct.pack(">H%dh" % (2 * len(pairs)), len(pairs), *[v for q in pairs for v in q])
    if major == 1:
        return d, list(range(8))
    if null:
        return d + struct.pack(">II", 0, 0), list(range(8)) + list(range(len(d), len(d) + 8))
    big = large and rng.random() < 0.02         # more of everything, and offsets past 64 KB
    regions = [region(rng, n) for _ in range(rng.randint(40, 400) if big else rng.randint(1, 8))]
    mapped = big or rng.random() < 0.8
    subs, spots = [], []
    for k in range(rng.randint(100, 300) if big else rng.randint(1, 4) if mapped else rng.randint(1, 2)):
        long = rng.random() < 0.4
        use = rng.sample(range(len(regions)), rng.randint(0 if k else 1, min(40, len(regions))))
        use = use if rng.random() < 0.3 else sorted(use)
        words = rng.randint(0, len(use))
        items = rng.randint(1, 6) if mapped else rng.choice((n, n, n + 1, max(1, n - 1)))
        s = struct.pack(">3H%dH" % len(use), items, words | long << 15, len(use), *use)
        for _ in range(items):
            row = [delta(rng, long) for _ in use]
            most = 32767 if long else 127
            row = row[:words] + [max(-most, min(most, v)) for v in row[words:]]
            s += struct.pack(">%d%s%d%s" % (words, "hi"[long], len(use) - words, "bh"[long]), *row)
        subs.append((items, s, 6 + 2 * len(use)))
    lines = struct.pack(">2H", n, len(regions)) + b"".join(struct.pack(">3h", *q) for r in regions for q in r)
    head, at, body = struct.pack(">H", 1), 8 + 4 * len(subs), b""
    parts = [s for _, s, _ in subs] + [lines] + [b"\0" * 70000] * big
    order = list(range(len(parts)))
    rng.shuffle(order)
    off = [0] * len(parts)
    for i in order:
        off[i] = at + len(body)
        body += parts[i]
    list_at, off = off[len(subs)], off[:len(subs)]
    store = head + struct.pack(">IH", list_at, len(subs)) + struct.pack(">%dI" % len(subs), *off) + body
    index = b""
    if mapped:
        wide = big or rng.random() < 0.3
        bits = 16 if wide else rng.randint(3, 6)
        size = 4 if wide else rng.randint(1 if bits < 7 else 2, 4)
        read = []
        for _ in range(rng.choice((n, n, n, rng.randint(1, n), n + 3))):
            outer = rng.randrange(len(subs))
            v = (outer << bits) + rng.randrange(subs[outer][0])
            read.append(0xFFFFFFFF if wide and rng.random() < 0.3 else v)
        form = rng.random() < 0.3
        index = struct.pack(">BBI" if form else ">BBH", form, size - 1 << 4 | bits - 1, len(read))
        index += b"".join(v.to_bytes(size, "big") for v in read)
    base = len(d) + 8
    first = rng.random() < 0.5
    at_map, at_store = (base, base + len(index)) if first else (base + len(store), base)
    spots = list(range(8)) + list(range(base - 8, base)) * 2
    if mapped:
        spots += list(range(at_map, at_map + min(len(index), 12))) * 2
    spots += list(range(at_store, at_store + 8 + 4 * len(subs))) * 2
    spots += list(range(at_store + list_at, at_store + list_at + min(len(lines), 40)))
    for o, (_, _, length) in zip(off, subs):
        spots += list(range(at_store + o, at_store + o + length)) * 2
    d += struct.pack(">II", at_map if mapped else 0, at_store)
    return d + (index + store if first else store + index), spots


def font_of(rng, n=None, large=False):
    """(its other tables, avar, where to break it, its axes)."""
    n = n or rng.choice((1, 2, 2, 3, 4, 6, 9, 12))
    axes = []
    for _ in range(n):
        lo, mid, hi = sorted(rng.randint(-100 * ONE, 100 * ONE) & rng.choice((-ONE, -ONE, -1)) for _ in range(3))
        axes.append((lo, rng.choice((mid, mid, mid, lo, hi)), hi))
    named = [[value(rng, a) for a in axes] for _ in range(rng.choice((0, 0, 2)))]
    fvar = struct.pack(">8H", 1, 0, 16, 2, n, 20, len(named), 4 + 4 * n)
    for i, a in enumerate(axes):
        fvar += struct.pack(">4s3iHH", b"A%03d" % i, *a, 0, 256)
    for q in named:
        fvar += struct.pack(">2H%di" % n, 257, 0, *q)
    avar, spots = avar_of(rng, n, large)
    return shell(), fvar, avar, spots, axes


def value(rng, axis):
    """A place on one axis, or a little past its end; ⚠ not past one the default is at, which FreeType has at -1 or 1
    and the format's text, HarfBuzz and rekha at 0."""
    lo, mid, hi = axis
    kind = rng.random()
    if kind < 0.6:
        return rng.randint(lo, hi)
    return rng.choice((lo, mid, hi, lo - 5 * ONE * (lo < mid), hi + 5 * ONE * (hi > mid)))


def finished(tables, fvar, avar):
    return packed(tables | {b"fvar": fvar, b"avar": avar})      # avar last, so the file ends where it does


def broken(rng, avar, spots):
    b = bytearray(avar)
    for _ in range(rng.choice((1, 1, 1, 2, 3))):
        b[rng.choice(spots)] = rng.choice((0, 1, 2, 255, 128, rng.randrange(256)))
    if rng.random() < 0.15:
        b = b[:rng.randint(8, len(b))]
    return bytes(b)


def say_to(bad, what):
    def say(message):
        bad.append(what)
        if len(bad) <= 12:
            print(("  MISMATCH %s: %s" % (what, message))[:1500])
    return say


def told(what, count, n, bad):
    print("%s: %d fonts, %d coordinates, %d of them moved by the store: %d mismatched"
          % (what, count, n["axes"], n["moved by the store"], len(bad)))


def built_sound():
    rng, bad, n = random.Random(20261224), [], collections.Counter()
    jobs = []
    for i in range(SOUND):
        many = (64, 65, 92, 128, 256)[i // 4 % 5] if i % 4 == 0 and i < 80 else None
        tables, fvar, avar, _, axes = font_of(rng, many, True)
        # ⚠ with a byte more: FreeType will not go to the end of the file, not even to read a row of no deltas there
        jobs.append((finished(tables, fvar, avar) + b"\0", len(axes),
                     [[value(rng, a) for a in axes] for _ in range(PLACES)]))
    for i, ((data, _, places), got) in enumerate(zip(jobs, ask(jobs))):
        if got is None:
            say_to(bad, "font %d" % i)("rekha has no axes")
            continue
        f = Font(data)
        n["no segment map"] += f.bare
        for k, (values, coords) in enumerate(zip(f.named + places, got[0] + got[1])):
            compare(f, values, coords, n, say_to(bad, "font %d at place %d" % (i, k)))
    told("sound", SOUND, n, bad)
    print("sound: %d wrapped in FreeType; %d fonts with no segment map, which it does not read"
          % (n["wrapped"], n["no segment map"]))
    print("sound: in 14 bits, %d otherwise in HarfBuzz, %d of them for a region it has off at 0, the others up to %d; "
          "in fontTools %d ties, and %d past their map's end stay"
          % (n["otherwise in HarfBuzz"], n["off at 0"], n["the furthest"], n["ties"], n["past the map"]))
    return not bad


def built_broken():
    rng, bad, n = random.Random(20261225), [], collections.Counter()
    fonts, jobs = [], []
    while len(fonts) < 150:
        fonts.append(font_of(rng))
    for i in range(BROKEN):
        tables, fvar, avar, spots, axes = fonts[i % len(fonts)]
        jobs.append((finished(tables, fvar, broken(rng, avar, spots)), len(axes), [[value(rng, a) for a in axes]]))
    for i, ((data, _, places), got) in enumerate(zip(jobs, ask(jobs))):
        say = say_to(bad, "broken font %d" % i)
        if got is None:
            say("rekha has no axes")
            continue
        f = Font(data, sound=False)
        n["store read"] += f.rekha.store is not None
        compare(f, places[0], got[1][0], n, say)
    told("broken", BROKEN, n, bad)
    print("broken: %d stores read; %d coordinates otherwise in FreeType, which refuses %d places, and %d in HarfBuzz"
          % (n["store read"], n["otherwise in FreeType"], n["refused by FreeType"], n["otherwise in HarfBuzz"]))
    return not bad


# ---------------------------------------------------------------- real fonts
def installed(path):
    """One font: (what it counted, how many mismatches), or None when it has no avar."""
    data, name = open(path, "rb").read(), os.path.basename(path)
    if not table_at(data, b"avar") or not table_at(data, b"fvar"):
        return None
    f, n, bad = Font(data), collections.Counter(), []
    rng = random.Random(name)
    places = od.locations(path, 0) + [[rng.randint(lo, hi) for lo, _, hi in f.axes] for _ in range(6)]
    got, = ask([(data, len(f.axes), places)])
    if got is None:
        say_to(bad, name)("rekha has no axes")
        return n, len(bad)
    n["fonts"] += 1
    n["with a store"] += f.rekha.store is not None
    for k, (values, coords) in enumerate(zip(f.named + places, got[0] + got[1])):
        n["places"] += 1
        compare(f, values, coords, n, say_to(bad, "%s at place %d" % (name, k)))
    return n, len(bad)


def directory(where):
    paths = [p for p in sorted(glob.glob(os.path.join(where, "**", "*.[to]t[fc]"), recursive=True))
             if open(p, "rb").read(4) != b"ttcf"]
    n, bad = collections.Counter(), 0
    with ProcessPoolExecutor(od.JOBS) as ex:
        for one in ex.map(installed, paths):
            if one:
                far = max(n["the furthest"], one[0]["the furthest"])
                n.update(one[0])
                n["the furthest"] = far
                bad += one[1]
    print("%d fonts with an avar, %d of them with a store, at %d places: %d coordinates, %d of them moved by the "
          "store: %d mismatched"
          % (n["fonts"], n["with a store"], n["places"], n["axes"], n["moved by the store"], bad))
    print("%d wrapped in FreeType; in 14 bits, %d otherwise in HarfBuzz, %d the furthest; in fontTools %d ties, and %d "
          "past their map's end stay" % (n["wrapped"], n["otherwise in HarfBuzz"], n["the furthest"], n["ties"],
                                         n["past the map"]))
    return n["fonts"] and not bad


def quoted(part):
    """One part's answer and all it printed: the parts run at once and print in turn."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ok = part()
    return ok, out.getvalue()


def built():
    with ProcessPoolExecutor(2) as ex:
        said = list(ex.map(quoted, (built_sound, built_broken)))
    print("".join(s for _, s in said), end="")
    return all(ok for ok, _ in said)


def main(argv):
    try:
        import uharfbuzz as hb
    except ImportError:
        sys.exit("avar2_diff: needs uharfbuzz (scripts/requirements-differentials.txt)")
    print("FreeType %s, HarfBuzz %s" % (ftshim.version_string(), hb.version_string()))
    build()
    ok = directory(argv[1]) if len(argv) > 1 else built()
    print("avar2_diff: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

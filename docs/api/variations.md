# Variations

> **Frozen as of 0.9.0.** Signatures and documented answers hold through 1.x; the `src/` header a call sits under is the normative text. Sentinel first, `rekha_font_error` second ([README](README.md) rule 2).

A variable font's axes (`fvar`, normalised through `avar` 1.0 and 2.0) are set per handle:
`rekha_var_set_axis` / `rekha_var_set_instance` / `rekha_var_reset` change what every later
`rekha_load_glyph`, advance and metric reader answers for that font, and mark a cached hint
context stale (call `rekha_hint_ctx` again — [`hint.md`](hint.md) rule 2). The first setter
allocates the coordinate and region-scalar arrays on the seam; setters are not per-glyph calls.
Coordinates are 16.16 **user** units on the way in and normalised 16.16 (−1.0 … 1.0) from
`rekha_var_coord`. The three delta readers expose what `HVAR` / `MVAR` add, for a consumer
applying a metric of its own.

**What is not read (1.1.2).** A table whose structure FreeType 2.14.3 would refuse is treated as
absent, at open: an `avar` whose axisCount is not `fvar`'s; a `gvar` whose axisCount is not
`fvar`'s, or whose glyph offset array runs backwards (FreeType raises such an entry instead — a
stated divergence); an `HVAR`, `VVAR` or `MVAR` whose ItemVariationStore is not one FreeType loads
(format 1, a region list over exactly `fvar`'s axes, fewer than 32,768 regions, every subtable's
word deltas ≤ region indexes ≤ regions and each index a region), or whose advance map names a
subtable the store lacks. A map with no entries is no map: the glyph id is the inner index (1.2.6). A NULL subtable offset is "no variation" (the spec's rule): the default,
answered as success. Inside `gvar`, a tuple with no point numbers of its own in a glyph that
shares none names no points and is skipped (FreeType and fontTools skip it), and a point number
that repeats has its deltas ADDED. Through 1.1.1 every one of these was read anyway.

**`avar` 2.0 (1.3.1).** After the segment maps, its variation store moves each axis by a delta that depends on where the
others are: in a font of dozens of parametric axes, weight, width and optical size drive the rest. Through 1.3.0 only
the segment maps applied, and such a font was drawn at another place than the one asked for. So:

- **setting one axis may move others**, and `rekha_var_coord` answers where they are;
- the store is read at the place the segment maps give, also where that is past ±1.0, and its delta rounded once in
  1/16,384ths, as FreeType, HarfBuzz and fontTools have it; what the two come to is then held to ±1.0. An axis past the end of the table's index map takes the map's last entry;
- a store or an index map that breaks the rules above is not read, and the segment maps stand. A delta past 1,048,576
  of those units leaves its axis where they put it;
- a 2.0 table may have no segment maps at all. FreeType 2.14.3 drops such a table; HarfBuzz and fontTools read it;
- a font nobody has moved is drawn at its defaults, whatever the store would say there: a region with no axis of its
  own takes effect only once an axis is set.

**Up to 256 axes** (1.3.1, from 64): both faces of Amstelvar, with 90 and 92, answered no axes at all before. A font
with more is one at its defaults.

**Up to 32,767 regions are used** (1.2.6; past 4,096 every delta was 0). A store's region scalars are worked out
once per axis setting, by the first metric that needs them, and kept: through 1.2.5 every query worked them out
again. A `gvar` delta keeps its fraction until the glyph's deltas are summed, and is rounded once, as FreeType's is
(1.2.6; each tuple was rounded before, up to 4 units off on a face with many).

**What the frozen readers leave at the default instance (1.3.0)**, each with a call of its own: the kerning
(`rekha_kern_pair_varied`, [`kern.md`](kern.md)), and the advances of a face with a `gvar` and no HVAR or VVAR
(`rekha_advance_width_resolved` and `rekha_advance_height_resolved`, [`metrics.md`](metrics.md)). HVAR's
right-side-bearing map is applied by `rekha_right_side_bearing`. GDEF's store, which the kerning reads, is held to
the rules above and dropped whole when it fails them.

## Functions

### `rekha_hvar_advance_delta(font, gid)`

```cyrius
fn rekha_hvar_advance_delta(font, gid): i64
```

Answers how much glyph `gid`'s advance width moves at the current axis setting, in design units (not 16.16), summed over every region and rounded HALF UP once. Returns 0 when `font` is 0, `gid` < 0, the font has no HVAR, no axis is set (rekha_var_live == 0), or the store/map refuses (major version != 1, indices out of range, wordDeltaCount > regionIndexCount, a delta beyond REKHA_VAR_MAXDELTA = 1048576 design units — and, at open since 1.1.2, a store FreeType would not load, which leaves the font with no HVAR) — the advance then stays at its DEFAULT, never half-varied; it never sets a RekhaErrCode and 0 is indistinguishable from a true zero delta. Does not allocate. An absent advance map means the glyph id IS the inner index.

<!-- src/hvar.cyr:347 -->

### `rekha_hvar_lsb_delta(font, gid)`

```cyrius
fn rekha_hvar_lsb_delta(font, gid): i64
```

Answers how much glyph `gid`'s left side bearing moves at the current axis setting, in design units, via the lsb DeltaSetIndexMap at HVAR+12. ⛔ THE TWO MAPS DEFAULT DIFFERENTLY: an absent (NULL) lsb map answers 0, never an implicit row, whereas an absent advance map means the gid is the inner index. Returns 0 likewise when `font` is 0, `gid` < 0, the font has no HVAR, no axis is set, or the table refuses; never sets a RekhaErrCode; does not allocate. ⚠ rekha_left_side_bearing (src/sfnt.cyr) applies this delta but neither glyf loader places an outline by it (rekha_lsb_raw), following FreeType 2.14.3 (ref2143/ttdriver.c:559) — on a variation instance with an lsb map the two differ by the delta; pinned in docs/development/roadmap.md.

<!-- src/hvar.cyr:396 -->

### `rekha_mvar_delta(font, tag)`

```cyrius
fn rekha_mvar_delta(font, tag): i64
```

Answers how much the font-wide metric named by the four-byte `tag` (e.g. REKHA_MVAR_HASC = 0x68617363 'hasc') moves at the current axis setting, in design units, by a linear scan of MVAR's ValueRecords. Returns 0 when `font` is 0, there is no MVAR, no axis is set, the tag is absent, valueRecordSize < 8, the record array runs past the table, the store offset is < 12, or the ItemVariationStore refuses (since 1.1.2 a store FreeType would not load leaves the font with no MVAR, from open); never sets a RekhaErrCode (0 is also a legal delta); does not allocate. Tags rekha has no reader for are SKIPPED, not refused; hhea's ascender/descender/lineGap have no MVAR tag and do not move.

<!-- src/hvar.cyr:403 -->

### `rekha_var_axis_count(font)`

```cyrius
fn rekha_var_axis_count(font): i64
```

Number of fvar axes the font declares. Returns 0 for a null font, a font with no fvar, or an fvar the resolver refused (majorVersion != 1, axisCount < 1 or > 256 (64 through 1.3.0), axisSize < 20, or axis records past the table end). Never records a RekhaErrCode (rekha_var_resolve never fails an open); no allocation.

<!-- src/var.cyr:70 -->

### `rekha_var_axis_tag(font, i)`

```cyrius
fn rekha_var_axis_tag(font, i): i64
```

Axis i's four-byte tag as a big-endian u32 (e.g. 'wght'), read at record offset 0. Returns 0 for a null font or an index outside [0, rekha_var_axis_count). No allocation, no RekhaErrCode.

<!-- src/var.cyr:84 -->

### `rekha_var_axis_name_id(font, i)`

```cyrius
fn rekha_var_axis_name_id(font, i): i64
```

The axisNameID of axis i (u16 at record offset 18), to pass to rekha_name_utf8 for the label text. Returns 0 when the font has no such axis (null font or bad index). No allocation, no RekhaErrCode.

<!-- src/var.cyr:101 -->

### `rekha_var_axis_min(font, i)`

```cyrius
fn rekha_var_axis_min(font, i): i64
```

Axis i's minValue as a signed 16.16 user value (fvar Fixed at record offset 4, sign-extended from the u32 read: v >= 0x80000000 -> v - 0x100000000). Returns 0 for a bad index or null font. No allocation, no RekhaErrCode.

<!-- src/var.cyr:108 -->

### `rekha_var_axis_default(font, i)`

```cyrius
fn rekha_var_axis_default(font, i): i64
```

Axis i's defaultValue as a signed 16.16 user value (fvar Fixed at record offset 8, sign-extended). Returns 0 for a bad index or null font. No allocation, no RekhaErrCode.

<!-- src/var.cyr:109 -->

### `rekha_var_axis_max(font, i)`

```cyrius
fn rekha_var_axis_max(font, i): i64
```

Axis i's maxValue as a signed 16.16 user value (fvar Fixed at record offset 12, sign-extended). Returns 0 for a bad index or null font. No allocation, no RekhaErrCode.

<!-- src/var.cyr:110 -->

### `rekha_var_instance_count(font)`

```cyrius
fn rekha_var_instance_count(font): i64
```

Number of fvar named instances the font ships. Returns 0 for a null font, no instances, or an instance array the resolver refused (instanceCount > 4096, instanceSize other than axisCount x 4 + 4 or axisCount x 4 + 6, or records past the table end); a refused instance array loses only the instances, the axes stay. No allocation, no RekhaErrCode.

<!-- src/var.cyr:466 -->

### `rekha_var_instance_name_id(font, i)`

```cyrius
fn rekha_var_instance_name_id(font, i): i64
```

Instance i's subfamilyNameID (u16 at record offset 0), to pass to rekha_name_utf8. Returns 0 when there is no such instance. No allocation, no RekhaErrCode.

<!-- src/var.cyr:481 -->

### `rekha_var_instance_ps_name_id(font, i)`

```cyrius
fn rekha_var_instance_ps_name_id(font, i): i64
```

Instance i's postScriptNameID (u16 at record offset 4 + axisCount x 4). Returns 0 when there is no such instance or when instanceSize != axisCount x 4 + 6 — ⚠ the field is OPTIONAL and its presence is told by instanceSize alone. No allocation, no RekhaErrCode.

<!-- src/var.cyr:490 -->

### `rekha_var_instance_flags(font, i)`

```cyrius
fn rekha_var_instance_flags(font, i): i64
```

Instance i's flags u16 (record offset 2); every bit is reserved as of OpenType 1.9. Returns 0 when there is no such instance. No allocation, no RekhaErrCode.

<!-- src/var.cyr:499 -->

### `rekha_var_instance_coord(font, i, a)`

```cyrius
fn rekha_var_instance_coord(font, i, a): i64
```

Instance i's coordinate on axis a as a signed 16.16 USER value (record offset 4 + a x 4, sign-extended from the u32). Returns 0 when either index is out of range — ⚠ 0 is a real coordinate on most axes, so check rekha_var_instance_count and rekha_var_axis_count first. No allocation, no RekhaErrCode.

<!-- src/var.cyr:507 -->

### `rekha_var_set_instance(font, i)`

```cyrius
fn rekha_var_set_instance(font, i): i64
```

Puts every axis at instance i's user coordinates, so the next rekha_load_glyph draws that style. Returns 1, or 0 when there is no such instance or an allocation is refused, which leaves every axis where it was (1.2.6). ⛔ It sets EVERY axis, including ones the instance leaves at default — a named instance is a whole location. Allocates on first use exactly as rekha_var_set_axis does and marks a cached hint context stale; no RekhaErrCode.

<!-- src/var.cyr:518 -->

### `rekha_var_coord(font, i)`

```cyrius
fn rekha_var_coord(font, i): i64
```

The normalized 16.16 coordinate axis i currently sits at (after avar), in [-65536, 65536] — an avar map that points past ±1.0 is clamped to it, and an axis whose fvar min / default / max are out of order sits at 0, FreeType's rule (1.1.2); 0 at the default location and until rekha_var_set_axis moves it. ⚠ Under an avar 2.0 with a variation store, setting ANOTHER axis may move this one (1.3.1). Returns 0 for a null font, an index outside [0, rekha_var_axis_count), or before the coordinate array exists — 0 is indistinguishable from 'at default'. No allocation, no RekhaErrCode.

<!-- src/var.cyr:534 -->

### `rekha_var_set_axis(font, i, value)`

```cyrius
fn rekha_var_set_axis(font, i, value): i64
```

Puts axis i at value (16.16 USER units, the scale fvar's min / default / max use), normalizes it, applies avar, rebuilds CFF2's region scalars and forgets the metrics', and marks a cached rekha_hint_ctx stale via a forward call to rekha_hint_axes_changed so the next rekha_hint_ctx re-runs prep. Returns 1 on success, 0 for a null font, a font with no axes, a bad index, or an allocation failure — which leaves the previous location in force (through 1.1.1 the coordinate moved while the scalars did not); no RekhaErrCode. avar is read inside its own declared length, never from the bytes after it. ⚠ ALLOCATION: the coordinates (40 bytes and 8 for each axis, 16 under an avar 2.0 with a store; 512 through 1.3.0), the region scalars (88 bytes, 8 for each region of HVAR, VVAR, MVAR and the stores of GDEF and avar, and for a CFF2 store 8 for each of its regions, at least 32,768; nothing on a face with none of the six; 32,768 on every face through 1.2.5) and, on a face with `gvar`, gvar's 266,508-byte scratch are allocated on the first call, reused after, and never freed — the scratch here since 1.1.2, so that no glyph load allocates a block the handle keeps (through 1.1.1 the first varied load did, and one under a per-frame arena left the handle writing into reissued memory). ⚠ It changes what EVERY later rekha_load_glyph returns for this font and is not cheap enough for a per-glyph call: set the axes once, then draw.

<!-- src/var.cyr:555 -->

### `rekha_var_reset(font)`

```cyrius
fn rekha_var_reset(font): i64
```

Puts every axis back at its default: zeroes the coordinates if the array exists, sets the region-scalar count (font+328) to 0, and marks a cached hint context stale as rekha_var_set_axis does. The default is every coordinate at 0, also where avar 2.0's store would move one from there. Returns 1 when the font has axes, 0 for a null font or one with no axes. Does not allocate or free; no RekhaErrCode.

<!-- src/var.cyr:669 -->

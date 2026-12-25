# Kerning

> **Frozen as of 0.9.0.** Signatures and documented answers hold through 1.x; the `src/` header a call sits under is the normative text. Sentinel first, `rekha_font_error` second ([README](README.md) rule 2).

`rekha_kern_pair(font, left, right)` answers the pair adjustment in design units from `GPOS`
pair positioning when the font has it — the union of every `kern` feature's lookups, at the
default axis location — and from the legacy `kern` table (formats 0 and 2) otherwise;
`rekha_kern_source` says which. The two table-specific readers are there for a consumer that
wants one source only. `rekha_char_kern` is the codepoint form; `rekha_kern_pair_px` the
pixel form, rounded half up.

**A variable font's kerning (1.3.0).** Those calls answer the default instance's kern whatever the axes say.
`rekha_kern_pair_varied` answers the kern at the current axis setting: 'AV' in AdwaitaSans is -140 of 2,048 units at
weight 400, the default, and -180 at 900.

## Functions

### `rekha_gpos_kern_present(font)`

```cyrius
fn rekha_gpos_kern_present(font): i64
```

Answers 1 when the font carries a version-1 GPOS table with at least one `kern` FeatureRecord whose lookups resolve (any lookup type — a feature whose lookups are all types rekha skips still answers 1; `programs/gpos_test.cyr` holds it to that), else 0; 0 for a null handle. The first call lazily resolves the lookups into one sd_alloc of REKHA_GPOS_MAXLOOKUP x 8 = 512 bytes and writes the handle (+592/+600), so it is not thread-safe across a shared handle. 0 also when that walk is refused (a 65th distinct lookup, more than REKHA_GPOS_MAXPAIRS entries walked, or more than REKHA_GPOS_MAXSUB subtables kept); a refused allocation is not cached, so the next query tries again. It never sets a RekhaErrCode: rekha_font_error is untouched by anything in gpos.cyr.

<!-- src/gpos.cyr:403 -->

### `rekha_gpos_kern_pair(font, l, r)`

```cyrius
fn rekha_gpos_kern_pair(font, l, r): i64
```

The first glyph's XAdvance adjustment for glyph pair (l, r) from GPOS alone, in design (font) units, usually negative. Returns 0 — with NO RekhaErrCode recorded — for a null font, l or r < 0 or > 65535, no GPOS, no `kern` feature, or a pair no PairPos matches, so 0 is indistinguishable from a real kern of zero except via rekha_gpos_kern_present / rekha_kern_source. ⛔ Lookups ACCUMULATE (the sum over every deduplicated `kern`-feature lookup) while within one lookup the FIRST subtable that matches wins; only lookup type 2 (or 9 wrapping a 2) is consulted; Device / VariationIndex deltas are ignored so a variable font answers its default instance; the first query allocates 512 bytes via rekha_gpos_lookups.

<!-- src/gpos.cyr:414 -->

### `rekha_kern_present(font)`

```cyrius
fn rekha_kern_present(font): i64
```

Returns 1 when the handle resolved a legacy `kern` table rekha can walk (Microsoft version 0 or Apple 0x00010000), else 0; a 0 handle returns 0. Allocates nothing and records no RekhaErrCode. ⚠ 0 does NOT mean the font has no kerning — a modern face keeps it in GPOS; `rekha_kern_source` is the question to ask.

<!-- src/kern.cyr:113 -->

### `rekha_kern_table_pair(font, l, r)`

```cyrius
fn rekha_kern_table_pair(font, l, r): i64
```

The adjustment for glyph pair (l, r) from the legacy `kern` table ALONE, in design units, usually negative. Returns 0 when the font has no `kern`, when l or r is < 0 or > 65535, when the pair is not in the table, or when every subtable that could carry it is one rekha skips (a format other than 0 and 2, non-HORIZONTAL, CROSS_STREAM, MINIMUM, Apple's VARIATION); OVERRIDE subtables replace the accumulated total, others add. Format 2, the class-based table, is read since 1.2.5 and was skipped before: a glyph outside its class tables does not kern, and a pair whose row, column or cell the table's own fields contradict answers 0, where HarfBuzz may answer a number. The LAST Microsoft subtable's declared length is not read (1.2.2): it is a u16, too small to state more than 10,920 pairs, and such a font declares it modulo 65,536 — the pair count is held to the end of the table instead, as HarfBuzz and fontTools hold it. Through 1.2.1 every pair of such a subtable answered 0. Any other length that is wrong still ends the walk. The walk is capped at REKHA_KERN_MAXSUB (256) subtables; allocates nothing and records no RekhaErrCode. ⚠ `rekha_kern_pair` is the one to call: since 0.6.6 it prefers GPOS.

<!-- src/kern.cyr:202 -->

### `rekha_kern_source(font)`

```cyrius
fn rekha_kern_source(font): i64
```

Answers where the font keeps its kerning: 0 neither, 1 the legacy `kern` table, 2 GPOS; a 0 handle returns 0. ⛔ NOT BOTH: GPOS wins when a face carries both, because such a face usually says the same thing twice and adding them would double every pair. Allocates nothing directly (the GPOS presence probe it calls resolves GPOS kern lookups lazily on first query) and records no RekhaErrCode.

<!-- src/kern.cyr:290 -->

### `rekha_kern_pair(font, l, r)`

```cyrius
fn rekha_kern_pair(font, l, r): i64
```

THE kerning adjustment for glyph pair (l, r) in design units, from wherever the font keeps it: GPOS when the font has a `kern` feature there (since 0.6.6), the legacy table otherwise; `rekha_kern_source` says which answered. Returns 0 for a 0 handle, an out-of-range gid (< 0 or > 65535), an absent pair, or a font with neither table; records no RekhaErrCode. Allocates nothing itself; the first GPOS query on a handle resolves its kern lookups lazily into one 512 B sd_alloc. ⛔ A GPOS `kern` feature that needs more than REKHA_GPOS_MAXLOOKUP (64) distinct lookups, walks more than REKHA_GPOS_MAXPAIRS (4,096) feature-lookup entries, or declares more than REKHA_GPOS_MAXSUB (1,024) subtables over the lookups it keeps — each one a PairPos evaluation per query — is refused WHOLE — never summed in part, as through 1.1.1 — and the face then kerns as one without GPOS kerning (the legacy table, if any). The host's 2,155 faces need at most 12 lookups, 29 entries and 19 subtables.

<!-- src/kern.cyr:300 -->

### `rekha_kern_pair_varied(font, l, r)`

```cyrius
fn rekha_kern_pair_varied(font, l, r): i64
```

The same adjustment at the current axis setting, in design units; since 1.3.0. Each GPOS value takes the delta its VariationIndex table names in GDEF's variation store, each delta rounded half up. It is `rekha_kern_pair`'s number at the default location, for a value with no such table, for a store or a row that cannot be read (that value stays at its default, never half-varied), for a pair whose lookups together would add up more than 32,768 region deltas (none of its values moves then), and for a font kerned by the legacy `kern` table, which has no variation. Returns 0 where `rekha_kern_pair` does; records no RekhaErrCode; allocates nothing itself (the first GPOS query on a handle resolves 512 B, as `rekha_kern_pair` says). ⚠ There is no pixel form: scale it as `rekha_kern_pair_px` scales, `floor((v * px_size + upem / 2) / upem)`, and note that `/` rounds a negative number towards 0. Hinting Device tables (formats 1 to 3) and GPOS FeatureVariations are not applied; no installed face has the first behind its kerning.

<!-- src/kern.cyr:312 -->

### `rekha_kern_pair_px(font, l, r, px_size)`

```cyrius
fn rekha_kern_pair_px(font, l, r, px_size): i64
```

The same adjustment as rekha_kern_pair scaled to whole pixels at `px_size`: floor((v * px_size + upem / 2) / upem), i.e. rounded HALF UP as every other rounding in rekha is. ⚠ Half up, not half away from zero: -1.5 px comes back -1. Returns 0 when units-per-em is <= 0 (including a 0 handle) or when the design-unit adjustment is 0; records no RekhaErrCode and allocates nothing itself (the first GPOS query on a handle resolves 512 B, as rekha_kern_pair says).

<!-- src/kern.cyr:319 -->

### `rekha_char_kern(font, cp1, cp2)`

```cyrius
fn rekha_char_kern(font, cp1, cp2): i64
```

The kerning adjustment between two CHARACTERS (codepoints cp1, cp2) in design units, mapped through cmap then answered by rekha_kern_pair. Returns 0 when either codepoint maps to gid 0 (unmapped, or no usable cmap) or the handle is 0; clears and may set rekha_font_error through rekha_char_to_glyph (OTHER "codepoint", NO_TABLE "cmap", BAD_SFNT "cmap glyph id"), and allocates nothing itself (the first GPOS query on a handle resolves 512 B, as rekha_kern_pair says).

<!-- src/kern.cyr:329 -->

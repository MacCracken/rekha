# rekha — Roadmap

> **Status:** stable — **1.3.1** (cyrius 6.7.24, sadish 0.12.1); the API frozen at 0.9.0 and
> promised for 1.x. Open filings: **none**. **Next: 1.4.0, the web containers.**
> Every item of work has a release below. | **Last updated:** 2026-12-24
>
> This file is the **forward ladder**: **▶ Next**, then **▶ Scheduled**, every release pinned.
> Shipped history lives in [`CHANGELOG.md`](../../CHANGELOG.md), with the measurement each claim
> rests on; the capability summary is [`README.md`](../../README.md)'s *Scope*. Nothing shipped is
> re-listed here: a finished item leaves.
>
> Every item carries a `path:line` or a grep, because an item nobody can check is a wish. Line
> numbers are as of 1.3.1; the function or message named beside each one is the durable anchor.

## What 1.x means here

rekha's promise is **"what the glyph is"**: font bytes in, outlines and the numbers that place them
out, for `sadish` to fill. 1.0.0 shipped it complete, correct and frozen; 1.1.0 – 1.1.3 held the
surface byte-identical across the cyrius 6.7.9, 6.7.18 and 6.7.24 pins, 1.2.0 added the first
call since, and 1.3.0 four more (CHANGELOG). Since 1.2.1 FreeType and fontTools, and since 1.2.5
HarfBuzz, hold every change to the exact totals in `scripts/differentials.expected`, from pinned
downloads (ADR 0011). Through 1.x, from the
stability promise in [`docs/api/README.md`](../api/README.md):

- **a new function, constant or enum member** arrives only in a minor, **x.y.0**;
- **an answer measured wrong** against the font's own tables or against FreeType is a bug, fixed in a
  **patch**, with the measurement;
- **a divergence `docs/api/` states** (variable instances hinted off-reference, `hdmx` unread) moves
  only with a measurement on a real font;
- **a lenient hinting mode** can arrive only as a new, opt-in call (ADR 0002).

## How the ladder is kept

- **The order is committed; the numbers are not.** A toolchain or ecosystem release that has to land
  first takes the next patch number and shifts the rest, as 1.1.0, 1.1.1 and 1.1.3 did.
- **New work does not go into a backlog.** It takes a slot: at the end of the unconditional lines
  (before the closeout), or ahead of something it outranks, with the reason written down.
- **A slot that adds a parser or a table reader ships with its own adversarial review**, rows in
  `programs/hostile_test.cyr`'s corpus and mutation loop, and a check in `scripts/ci-differentials.sh`
  with a font that carries the table. The full P(-1) ran as **1.2.6**, over what 1.2.x added, and recurs as
  **1.4.1**, the closeout over 1.3.0 – 1.4.0.
- **A slot marked *opens on request* waits for its entry condition.** When its turn comes without
  one, the next slot goes first and it keeps its number.

---

## ▶ Next — 1.4.0, the opens say why; metadata; one inflate per collection (minor)

The first slot of the ladder below.

---

## ▶ Scheduled — the 1.x ladder

### 1.4.x — the web containers, completed

#### 1.4.0 — the opens say why; metadata; one inflate per collection (minor)

- **`_why` twins for the container opens** — `rekha_font_open_woff` (`src/woff.cyr:248`),
  `rekha_font_open_woff2` / `_index` / `rekha_font_open_any` (`src/woff2.cyr:1605-1637`) — as 0.7.0
  gave `rekha_font_open` and `_index` theirs (`src/sfnt.cyr:308`, `:357`). They are the deepest
  pipeline in the library and answer a bare 0 (ADR 0004, ADR 0006).
- **Accessors for the metadata and private blocks**, which both readers validate for position only
  (`src/woff.cyr:37`, *"validated for position only and not copied"*; `src/woff2.cyr:49`) and the
  rebuilt SFNT never carries.
- **A cached decoded-collection handle**: `rekha_font_open_woff2_index` rebuilds the whole file per
  call (`src/woff2.cyr:1599`), so opening every face of an *n*-face collection inflates it *n* times,
  and `sd_alloc` has no free. The documented two-step (decode once, then `rekha_font_open_index`)
  stays.

#### 1.4.1 — the 1.3 – 1.4 closeout P(-1) (patch)

- The P(-1) over everything 1.3.0 – 1.4.0 adds: the GDEF reader, the resolvers, `avar` 2.0, the container
  accessors and the collection cache — each new reader in the mutation loop, its dossier beside
  [1.2.6's](../audit/2026-12-24-1.2.6-p-1.md).
- What 1.2.6 did not reach is that dossier's *Not covered*.

### Opens on request — 1.5.x onward

Each line below waits for its entry condition and keeps its number while it waits.

#### 1.5.0 — hinting the way a consumer asks (minor) — *opens when a consumer needs a glyph rekha draws unhinted fitted the way FreeType fits it*

- **FreeType's default-mode fallbacks in the glyph range only** (`HC_RANGE` 4, `src/hint.cyr:232`):
  `RCVT` past the table reads 0 (ref2143/ttinterp.c:2861-2868), a short stack reads zeros, a bad point
  is skipped, and a refusing component keeps its partial hinting instead of unhinting the whole glyph.
  A NEW opt-in call on the hinting context; `rekha_hint_glyph`'s answer stays (ADR 0002). The measured
  case: 17,158 of 2,812,516 loads (0.61%) over 50 host faces, none ASCII; AdwaitaMono-Regular refuses
  2,624 of 8,818 glyphs at 9 of 25 ppems (its arrows at 9 ppem).
- **`GETINFO` answers a consumer can set** — rotated, stretched, ClearType, the version — fixed today
  (`rekha_hint_op_getinfo`, `src/hint.cyr:2121`), so a consumer applying its own transform cannot tell
  the font.
- **An `hdmx`-aware hinted advance**, as a new call beside `rekha_hint_advance_px` (`src/hint.cyr:4646`,
  `:4652`; ref2143/ttgload.c:2302-2313): on a synthetic face 4 of 4 advances differ at the listed
  ppem; 0 of 1,751 host `glyf` fonts carry the table. **Two real faces do** (1.2.1): PT Serif Italic and
  Ubuntu Bold Italic, 69 listed sizes, 65,011 loads. rekha's fitted advance is the table's byte in all but
  28, and those are one glyph, Ubuntu's U+F000, whose byte is 0 where its `hmtx` advance is 977 units — so
  the call would so far change one glyph, to no width. It stays here.
- **Raisable load ceilings** — the five composite caps and the `gvar` work budget are internal
  constants (`src/glyf.cyr:133-137`, `REKHA_GVAR_MAXWORK` in `src/gvar.cyr`). A trip already
  reports `REKHA_ERR_OOM` named `"point cap"` / `"contour cap"` / `"glyph load cap"` / `"gvar budget"`
  (`docs/api/errors.md:19`, `docs/api/outline.md`); a consumer cannot raise them. **One host glyph
  trips one**: U+E783 in CodeNewRoman Nerd Font (a devicon, 4,220 points / 35 contours) is refused
  `"point cap"` in all 9 of its faces, where FreeType draws it — the only refusal of any code in
  every glyph of the host's 2,155 faces (1.1.2 sweep; through 1.1.1 it came back blank with
  `REKHA_OK`). Nothing else comes near: 1,129 hinted faces nest at most 5 deep and load at most 17
  glyphs; the `gvar` budget refuses 0 of 11,676 loads on the two `gvar` faces at their axis
  extremes; the most contours is 185.

#### 1.5.1 — variable instances hinted on reference (patch) — *opens with a hinted `gvar` face to measure (none on the host)*

- `cvar`; the hinted loader started from the outline `gvar` leaves before it is rounded to whole units, as
  FreeType's is (`rekha_gvar_apply_n`, `src/gvar.cyr`; the deltas themselves are summed in 16.16 and rounded
  once since 1.2.6); `pp1.y` and `pp2.y` of a varied composite unscaled, as FreeType leaves them;
  `prep` re-run only when the face has `cvar` (`rekha_hint_axes_changed`, `src/hint.cyr:931`;
  ref2143/ttgxvar.c:3993-3997); `GETINFO`'s variation bit and `GETVARIATION`'s gate as FreeType keeps
  them (`:2115`, `:2194`); the HVAR lsb delta on the hinted pp1 (`rekha_hint_hmetrics`, `:3671`;
  FreeType leaves `lsb_adjust` NULL, ref2143/ttdriver.c:559). `docs/api/hint.md` states the instance
  off-reference; it moves with the measurement, as a fix.

#### 1.6.0 — the default face as a profile (minor) — *opens with a consumer that would rather not vendor a generated `.cyr`*

- cyrius 6.6.19's `[embed]` (P2): `[embed] REKHA_FACE = "fonts/<face>.ttf"` and a `[lib.face]` profile
  producing `dist/rekha-face.cyr`, re-exporting the same ten names from an accessor module. ⛔ ADDED
  beside `fonts/face_data.cyr`, which stays — its path and ten accessors are frozen
  (`docs/api/open.md`, *The embedded default face*; agnos consumes it by path) — and so does
  `scripts/face2cyr.py`. ⚠ Measure first: a plain `[embed]` rides in every binary of this project
  (the 410,820 B face in each test binary) and shares cycc's 2 MiB string pool; cyrius refuses an
  `[embed]` name any stdlib leaf already declares (sankoch 2.8.3's notes).

#### 1.7.0 — colour, version 0 (minor) — *opens when a consumer asks (emoji in a UI toolkit)*

- **`COLR` v0 + `CPAL`**: a base glyph's layer list and palette entries, emitted as several `SdPath`s
  with an RGBA each — *N* of the outlines rekha already produces, through the existing seam.

#### 1.8.0 — readers shaped by a consumer (minor) — *each row opens when a consumer writes the loop itself*

- **GPOS script and language selection**: rekha takes the union of every `kern` feature's lookups
  (`src/gpos.cyr`'s header). Doing it properly puts a script and a language on the API — a design
  question before it is a walk.
- **GPOS FeatureVariations**, which give `kern` other lookups over part of an axis: a second lookup list per
  axis setting for `rekha_kern_pair_varied` (`src/gpos.cyr`'s header). None of the six variable fonts measured for
  1.3.0 has them in GPOS.
- **`STAT` style-name synthesis**: which values apply, the `axisOrdering` sort, the elidable names
  (`src/stat.cyr`'s header) — the consumer's, like `rekha_use_typo_metrics`, until two consumers
  write the same loop.
- **`post` glyph names**: format 2.0's index and the 258-name Macintosh standard order
  (`src/post.cyr:21`) — for tooling (PDF export, a debugger naming the glyph that failed); nothing
  rekha draws needs one.
- **A vertical origin derived when a font states none**: with no `VORG` the convention derives one
  from the bounding box and the top side bearing; rekha answers 0 and says so
  (`rekha_vorg_present`, `src/vert.cyr:189`), because a derived origin is a plausible wrong height for
  every glyph in a run. Wants a bbox accessor beside it.

#### 1.9.0 — the two questions that need a decision first — *opens with the decision*

- **CFF hinting**: `src/cff.cyr` parses `hstem` / `vstem` / `hintmask` for stem COUNT — enough to know
  how many mask bytes follow — and discards the hints, so "hinting" is two jobs and only TrueType's has
  been done. An ADR first (whether rekha hints CFF at all, and against which reference), then the
  slot.
- **`COLR` v1**: gradients, composites and transforms need paint capability sadish does not have. When
  a consumer asks, it is filed as a proposal in sadish (`docs/development/proposals/`) and this slot
  waits on it under *Blocked on a sibling*.

---

## Standing divergences from FreeType 2.14.3 — recorded decisions

Stated at each site, in CHANGELOG 0.8.1 / 0.8.2, and in `docs/api/hint.md`. They are decisions, not
work: kept for 1.x unless a slot above names them. The source comments that say *"pinned in
docs/development/roadmap.md"* point here. `src/hint.cyr` unless another file is named.

| divergence | where | stands as |
|---|---|---|
| **Refuses** what FreeType's default mode reads as 0 or skips: a control value past the table, a point outside its zone, a storage index, a short stack — the glyph reloads scaled and unhinted, named through `rekha_hint_error` | `"RCVT index"` `:2054`; `"MIAP cvt"` / `"MIRP cvt"` `:2716`, `:2974`; `rekha_hint_pt_ok` `:1233`; `rekha_hint_op_mem` `:2028`; `"stack underflow"` `:636` | kept (ADR 0002, confirmed for 1.x at 1.0.0); opt-in alternative → **1.5.0** |
| **Refuses** five operands FreeType's default mode ignores: an `SZPx` or `SHZ` zone past 1, an `SHC` contour past the zone's, a `CINDEX` past the stack, an `INSTCTRL` selector or value it does not define. In `prep` the refusal is the size's, which then has no hinted glyph | `"SZP zone"`, `"SHZ zone"`, `"SHC contour"`, `"CINDEX"`, `"INSTCTRL"` | kept (1.2.6, ADR 0002) — no program of 1,927 host face loads at 3 sizes has one |
| An `IF` or `ELSE` left open at the end of a function is **refused**, where FreeType's skip runs on into the bytes after it; an `IDEF` of `0x92` runs without the extra stack slot FreeType gives that opcode | `rekha_hint_skip_if`, `"ELSE without EIF"`; `rekha_hint_exec` | kept (1.2.6) — only damaged programs do it |
| A program refusal unhints the **whole** glyph, where FreeType keeps a partially hinted component | `:3640-3642`; the file header, `:27-28` | kept; → **1.5.0**'s opt-in mode |
| `SHZ` in a NESTED composite's program: FreeType walks `first_point` slots past its contours and writes past its points array; rekha **clamps** at the sub-zone's end | `rekha_hint_op_shz` `:2530`; `rekha_hint_first_point` `:1105`; unit rows `comp_nested_first_point`, `comp_nested_shz_low` | kept — FreeType's is an out-of-bounds write |
| FreeType's composite recursion cap of 100 is not modelled; the outline loader's caps apply and the zone is sized from `maxp` | `src/glyf.cyr:133-137`; `REKHA_HINT_MAXZONE` `:316`; `"glyph zone cap"` / `"contour cap"` `:973-974` | kept; on 1,129 hinted host faces they refuse nothing |
| The **scan-type bits** FreeType ORs into an instructed glyph's first tag byte are not kept | `rekha_hint_outline`'s header, `:4599` | kept; the oracle masks with 0x19 |
| **`hdmx` is not read** | `:4646`, `rekha_hint_advance_px` `:4652` | → **1.5.0** (a new call); 28 of 65,011 loads differ on the two real faces measured (1.2.1) |
| **Variable instances are hinted off-reference** (no `cvar`, a start from whole units, `prep` re-run on every axis change, the variation bit, the lsb delta on pp1, a composite's `pp1.y` / `pp2.y` scaled like its other phantoms) | `rekha_hint_glyph`'s header `:4450`; `rekha_hint_axes_changed` `:931`; `:2121`, `:2200`, `:3683` | → **1.5.1** |
| A `REPEAT` count past the last point is **clamped** — a leniency: FreeType refuses the glyph (ref2143/ttgload.c:451-452) | `src/glyf.cyr:250-254` | kept |
| Four `loca` rules FreeType sanitizes are **refused**: offsets running backwards, the last glyph's end past `glyf`, any other end or start past it, and an entry past a `loca` too short for `maxp`'s glyphs | `rekha_glyf_span`, `src/sfnt.cyr:823`; its header, `:805-815` | kept; empty on every face measured |
| An `OS/2` shorter than 78 bytes is absent to rekha, so `hhea` decides the vertical phantoms | `rekha_hint_vmetrics` `:3727` | kept — the saner rule |
| **Glyph-only bytecode is not run**: no non-empty `fpgm` / `prep` / `cvt ` answers `NO_TABLE "hint tables"`, where FreeType's default load autohints (ref2143/ftobjs.c:1006-1016) | `rekha_hint_present` `:391` | kept — rekha has no autohinter |
| A composite's `n_ins` or bytes past its `loca` span refuse `TRUNCATED "composite instructions"`; the twilight bound has no +4 band and is the running minimum in one load; org is filled and the phantom tags are 0 when no program runs | `:4313`; `rekha_hint_twilight_bound` `:3512`; `HC_TWCAP` `:263` | kept; the last is observed by nothing |
| A point, contour or reference index ≥ 65536 is **refused**, where FreeType's `FT_UShort` cast wraps it | `rekha_hint_pt_ok`'s comment, `:1228` | kept; only stack arithmetic reaches it |
| A backward jump before a function's own start is **refused** | `"jump out of range"` `:3290` | kept |
| The twilight zone is zeroed with its tags and font-unit positions per `prep`; a face whose `prep` is absent gets the default graphics state where 2.14.3 saves a stale one | `rekha_hint_run_prep` `:3582` (comment `:3574`) | kept — the second is a FreeType defect |
| FreeType's `LOOPCALL` / backward-jump caps and call depth 32 are not modelled: one budget of 1,000,000 steps for `fpgm`, one for `prep` and one for a whole glyph load (an instruction, one skipped, a point or slot one walks, 8 values pushed; 1.2.6) and a depth of 64 | `:119-120`; `rekha_hint_exec` `:3200`; `rekha_hint_call` `:3439` | kept |
| `INSTCTRL`'s operand order is unobserved in the corpus (the one real site pushes `1 1`); bits 1 and 2 follow `tt_loader_init`'s order on the glyph path | `:88`, `:1946-1955`; `rekha_hint_load_instctrl` `:4386` | kept |
| `GETINFO`'s answers are fixed: version 35, no ClearType, not rotated, not stretched, grayscale — 0 inside `fpgm`, as FreeType has it | `rekha_hint_op_getinfo` `:2121` | → **1.5.0** |
| A face with **no `hhea` or `hmtx`** opens, and its unhinted outlines stay where their records put them; the hinted loader takes the missing bearing as 0. FreeType does not open such a face, and HarfBuzz takes it as 0 | `rekha_glyf_origin`, `src/glyf.cyr`; `rekha_hint_hmetrics`, `src/hint.cyr` | kept — no reference to follow |
| A last `kern` subtable too long for its u16 length is read **whole**, as HarfBuzz and fontTools read it, where FreeType reads the pairs the declared length covers — 9,807 of PT Serif Italic's 20,730 — and answers 0 for the rest | `rekha_kern_table_pair`, `src/kern.cyr` | kept (1.2.2) |
| A `kern` subtable of **format 2** is read; FreeType 2.14.3 skips it. Rows count from the subtable, as Apple's text and HarfBuzz have it, where Microsoft's text counts them from the array. rekha holds each pair to `rowWidth` and to the array, and answers 0 when an offset is in the subtable's header, a row or a column is not one, or the cell is in a class table; HarfBuzz reads no `rowWidth` and answers what is there | `rekha_kern_f2`, `src/kern.cyr` | kept (1.2.5; ADR 0002) — only a table that contradicts itself parts the two |
| `cmap` formats 2, 8 and 10 are read **only in a font with no usable map of another format**, where FreeType takes the last Unicode record, (3,10) and (0,4) first, whatever its format; and a table of them with no entry is no map, where FreeType keeps it | `rekha_cmap_resolve`, `rekha_cmap_pick`, `src/cmap.cyr` | kept (1.2.3) — no font seen carries one, and none that had a map may change |
| `cmap` records under (0,5), other than format 14, and (2,1) are no Unicode map, where FreeType takes them; and a record of **offset 0** in a `cmap` of version 0 reads the header as a format 0 table, where FreeType skips it (formats 2, 8 and 10 skip it too) | `rekha_cmap_rank`, `rekha_cmap_pick`, `src/cmap.cyr` | kept — none of 2,174 host faces has any (1.2.3) |
| A **first directory entry** of a tag that lies past the file makes the table absent, where FreeType takes the next entry of that tag | `rekha_find_extent`, `src/sfnt.cyr` | kept (1.2.6) — a tag named twice is malformed either way |
| The **declared length** of a `cmap` subtable of format 0, 6, 12 or 13 is not held to its count, as HarfBuzz does not; FreeType drops one that is too short. And one bad **format 4** segment answers no glyph for its characters, where FreeType refuses the whole table | `rekha_cmap_fit`, `src/cmap.cyr` | kept (1.2.6) — reads are bound to the file; none of 305 host faces differs |
| A **WOFF or WOFF2** whose blocks overlap, are unaligned, or leave bytes no block owns is **opened**, where the specifications say to reject it and FreeType does | `rekha_woff_sfnt_size`, `src/woff.cyr`; `rekha_w2_ctx`, `src/woff2.cyr` | kept (1.2.6) — every read is inside the file, and no byte's meaning is in doubt |
| A WOFF2 whose rebuilt `glyf` does not fit the 16-bit `loca` it declares is **refused**; FreeType writes the offsets wrapped | `rekha_w2_glyf_all`, `src/woff2.cyr` | kept (0.4.6; recorded in 1.2.6) — none of 268 such web fonts comes near it since the flags are written in runs |
| A WOFF2 **collection** with a table no face names is refused, where FreeType opens it | `rekha_w2_coll`, `src/woff2.cyr` | kept (0.4.10; recorded in 1.2.6) |
| A CFF contour that ends where it began keeps its closing point, and a line of no length its point, which FreeType drops; a scaled component's half unit rounds up, where FreeType's rounds away from zero | `scripts/outline_diff.py`'s header, which checks both | kept — the drawn path is the same; ADR 0005 |
| A `gvar` glyph offset array that runs **backwards** is refused — the table is not read — where FreeType raises the entry to the running maximum (ttgxvar.c:1901-1923) | `rekha_gvar_resolve`, `src/gvar.cyr:568` | kept — the `loca` rule above; no host face has one |
| **`avar` 2.0** (1.3.1). An axis delta of 2.0 or more **counts whole**; FreeType's 32-bit sum wraps it, and draws a subset of Amstelvar in which every axis stands at its maximum with GRAD at -0.92 | `rekha_var_settle`, `src/var.cyr` | kept — FreeType's fault; HarfBuzz and fontTools agree with rekha |
| An `avar` 2.0 with **no segment maps** is read, as HarfBuzz and fontTools read it, where FreeType drops the table | `rekha_var_resolve`, `src/var.cyr` | kept (1.3.1) — the text allows it |
| A **broken store or index map** in an `avar` 2.0 drops the second stage whole and the segment maps stand. FreeType keeps what it had read of the store, and takes axis for row under a broken map; HarfBuzz 15.0.0 drops the segment maps too. A delta past 1,048,576 leaves its axis where the segment map put it | `rekha_avar_store`, `rekha_var_settle`, `src/var.cyr` | kept (1.3.1, ADR 0002) — damaged tables only |
| A GPOS **extension subtable whose offset is 0** is passed over and the lookup goes on; HarfBuzz drops the lookup | `rekha_gpos_kern_pair`, `src/gpos.cyr` | kept (1.2.6) — a damaged table either way |
| A **varied advance out of `gvar`** is the difference of its two phantom points, rounded once, as HarfBuzz and fontTools round it; FreeType rounds each point and can be 1 unit off. One that comes out below 0 is 0, where FreeType's wraps to 16 bits | `rekha_phantom_span`, `src/metrics.cyr` | kept (1.3.0) — ADR 0005's one rounding; the two agree on all 12,637 of the pinned fonts |
| **GDEF's variation store** is held to FreeType's rules for HVAR's: a region index past the list, or a region list over other axes than `fvar`'s, drops it whole and the kerning stays at its default, where HarfBuzz applies the rows it can read; a pair that would add up more than 32,768 region deltas stays there too | `rekha_gdef_resolve`, `src/gpos.cyr` | kept (1.3.0; ADR 0002) — FreeType applies no GPOS |
| **Hinting Device tables** (formats 1 to 3) behind a kern and **GPOS FeatureVariations** are not applied | `src/gpos.cyr`'s header | the first kept (1.3.0) — a pair is asked for in design units, and none of 2,184 faces has one there; the second → **1.8.0** |
| A `gvar` tuple cut off **inside its deltas** refuses the glyph, as HarfBuzz has it, where FreeType leaves that tuple out and applies the rest | `rekha_gvar_apply`, `src/gvar.cyr` | kept (1.2.6; ADR 0002) |
| An `avar` map is applied without the spec's −1 / 0 / +1 anchors. A coordinate below its first entry is left **unmapped**, as HarfBuzz leaves it, where FreeType extends the first segment; so is one whose segment runs backwards, where FreeType divides by the difference. Repeated entries are read as both read them (1.2.6) | `rekha_var_avar`, `src/var.cyr` | kept (1.1.2 audit; reworded in 1.2.6) |
| A **DeltaSetIndexMap** entry whose inner index is past its subtable varies nothing, as HarfBuzz has it; FreeType drops the whole HVAR, VVAR or MVAR for one | `rekha_dsim_ok`, `src/hvar.cyr` | kept (1.1.2; recorded in 1.2.6) |
| A **normalized coordinate** keeps 16.16, as FreeType's does, where the specification and HarfBuzz round it to 2.14 | `rekha_var_set_axis`, `src/var.cyr` | kept (1.2.6) — following the text would move 1 point in 300 to 770 of three real fonts away from FreeType |
| A CFF `hintmask` that brings stems of its own after the mask is in force is **refused**: FreeType reads no mask bytes there and runs them as operators | `src/cff.cyr:1100` | kept (1.1.2 audit) |
| A CFF `endchar` with two, three or more than four operands after the width is **refused**, where FreeType takes a `seac` of the top four; so is a curve operator with operands left over, which FreeType and HarfBuzz draw, each its own way | `rekha_cff_op`, `src/cff.cyr` | kept (1.1.2 audit; the curves recorded in 1.2.6) |
| A CFF charstring that runs **`random`** is refused; `roll` turns the top *n* operands, as the format's text says, where FreeType turns the bottom *n* | `rekha_cff_other`, `rekha_cff_roll`, `src/cff.cyr` | kept (1.2.6) — the two `roll`s agree when *n* is the whole stack |
| `callothersubr` and `pop` (12 16 and 12 17), which are Type 1's, clear the stack in a CFF like any operator it does not define, as in HarfBuzz and fontTools; FreeType ignores them and leaves the stack | `rekha_cff_other`, `src/cff.cyr` | kept (1.2.6) |
| A CFF or CFF2 **DICT past 65,536 bytes** is not read, and a glyph that needs it is empty; FreeType reads it whole | `rekha_cff_dict_op_max`, `src/cff.cyr` | kept (1.2.6) — the longest of 410 installed CFF faces is 93 bytes |
| A `seac` that names an **unassigned** Standard Encoding code is refused, as HarfBuzz refuses it, where FreeType and fontTools draw `.notdef` in that place | `rekha_cff_seac`, `src/cff.cyr` | kept (1.2.4) — a box is not the accent the font asked for |
| A CFF2 **FDSelect format 4** is read by HarfBuzz's rules: it starts at glyph 0, rises, names Font DICTs that exist, and ends between the font's last charstring and `maxp`'s last glyph, or the font has no outlines. FreeType 2.14.3 reads no format 4: it refuses a face with two or more Font DICTs, and with one never looks at the table | `rekha_cff2_fdselect_ok`, `src/cff2.cyr` | kept (1.2.4) |
| A CFF font with **more glyphs than its predefined charset lists** opens, and draws; FreeType refuses the face | `rekha_cff_resolve`, `src/cff.cyr` | kept (1.2.4) — the outlines are sound, and only a `seac` asks the charset anything |
| An outline past **4,096 points** is refused (OOM `"point cap"`); FreeType has no such cap. One host glyph trips it: CodeNewRoman Nerd Font's U+E783, 4,220 points, in 9 faces | `src/glyf.cyr:133` | → the raisable load ceilings item (1.x) |
| Every interpreter arithmetic result is **clamped** to TrueType's 32-bit range, where FreeType on LP64 keeps FT_Long values whole — a value past 2^31 that a later `DIV` brings back draws differently | `REKHA_HINT_CLAMP` `:127`; `rekha_hint_push` | kept — reached only by bytecode that leaves the 32-bit range (1.1.2 audit) |

---

## Blocked on a sibling

The rule: a missing sibling capability gets a filed proposal plus a line here — never "off the list".

| waiting on | filing | status |
|---|---|---|
| *(none open)* | | |

`COLR` v1 (1.9.0) files its sadish proposal the day a consumer asks for it.

⭐ **Closed, for the record:** the WOFF2 encoder filing (sankoch 2.8.4 shipped the encoder; rekha's
suite took it at 1.1.2, and 1.1.3 re-ran the fontTools differential and archived the filing). Both earlier rekha filings
against sankoch shipped in 2.8.0 — the Brotli decoder and the profile bundles that could not link —
and all three against cyrius shipped: the test-only-leaf channel (6.6.18 option 2, ADR 0010), RUN
programs as a coverage corpus (6.6.17), and `fuzz --poison` following a custom allocator seam
(6.6.18; adopted in 1.1.2).

## Out of scope — committed

Non-goals. Taking one on would change what rekha is.

- **Text shaping and layout** — GSUB, GPOS beyond pair kerning, BiDi, complex-script reordering, line
  breaking. rekha hands back outlines and advances; a shaping library consumes them. ⚠ **No such repo
  exists in the AGNOS stack yet**, and no slot is reserved for one — the siblings are a rasterizer, a
  bitmap-font provider, two tokenizers, a language corpus and a TTS grapheme-to-phoneme engine. That
  is a stack gap worth its own proposal when a consumer needs it, not a rekha item.
- **Rasterization, anti-aliasing, subpixel** — `sadish`. rekha owns *what the glyph is*, sadish owns
  *how it becomes pixels*, and the seam is the whole design.
- **Bitmap glyph sources** — `kashi` (PSF1 / PSF2, VGA-ROM, BDF, PCF). This includes the strikes
  embedded in OpenType files (`EBDT` / `EBLC` / `EBSC`, `CBDT` / `CBLC`, `sbix`): they are PNG and
  bitmap data, not outlines, and rekha is the *outline* half of the pair.
- **The `SVG ` table** — needs an SVG renderer, which is neither rekha nor sadish.
- **`MATH`** — math typesetting is a document engine's capability, with no AGNOS consumer.
- **PostScript Type 1 (`.pfa` / `.pfb`) and bare CFF files** — Type 1 is a dead format; a bare CFF
  has no `cmap`, no `hmtx` and no `head`, so it cannot drive rekha's own API.
- **Subsetting and font writing** — rekha is a reader. It emits SFNT bytes only to rebuild a container
  it was handed (`rekha_woff_decode`, `rekha_woff2_decode`).
- **A glyph → Unicode reverse map** — the forward direction answers the question consumers actually
  ask; reverse mapping serves text extraction, which nothing here does.

## What moves the ladder

- **A consumer hits a pinned item in a real font and can show it** — its slot moves up, with the
  reason written here.
- **A CVE or an audit finding** against a format rekha parses — it takes the next patch number.
- **A toolchain or ecosystem release that has to land first** — the next patch number, the rest shift.
- **An entry condition is met** — a consumer for 1.5.0 – 1.8.0; a hinted `gvar` face for 1.5.1; the
  ADR for CFF hinting or a consumer for `COLR` v1 (1.9.0).
- **A hinted `gvar` face turns up in the wild** — none exists on the host, so 1.5.1 was stated from the
  sources and a synthetic font, never measured on a real one.
- **`scripts/ci-differentials.sh` finds an answer the references do not give** — as 1.2.1's first run did.
- **A shaping library appears in the stack** and needs something from rekha that is not here.

## Where to look for…

- **Release history, with the measurements** → [`../../CHANGELOG.md`](../../CHANGELOG.md)
- **What rekha reads today** → [`../../README.md`](../../README.md), *Scope*
- **The API and its promise** → [`../api/README.md`](../api/README.md)
- **The threat model and supported versions** → [`../../SECURITY.md`](../../SECURITY.md)
- **Filings** → [`issues/`](issues/) (closed ones in [`issues/archived/`](issues/archived/))
- **The dependency floors and why** → [`../../README.md`](../../README.md), *Dependencies*

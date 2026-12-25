# Security policy

## Reporting a vulnerability

Report security issues to **security@agnosticos.org**. Do not open a public issue for one.
Say which release (`VERSION`), which entry point, and attach the font bytes that reach it if
you can — most findings so far reproduced with a crafted font under 300 bytes.

## What rekha is, and its threat model

rekha is a pure-Cyrius parser for TrueType / OpenType (and, in the WOFF bundle, WOFF 1.0 /
WOFF2) font bytes. **A font file is untrusted input.** A consumer hands rekha a buffer it
received from anywhere — a web font, a document, a USB stick — and every byte rekha reads is
checked against `len` before it is read. The invariants, each a check in code and a gate in
CI, not an aspiration:

- **No syscall in library code.** `src/`, the `dist/` bundles and `fonts/face_data.cyr` compute
  and return; every byte they write goes into a buffer the caller owns or an allocation the
  caller's `sd_alloc` hook granted. `.github/workflows/ci.yml` scans every tracked source with
  an *allowlist* (test programs may `write` and `exit`, nothing else; no spawn names, no
  process / dlopen includes, no inline `asm`), and `scripts/api_surface.py` lists every function from outside
  rekha the library may call, seventeen of them (1.2.6). None makes a syscall itself; `sd_alloc` without a
  consumer's hook is the standard library's allocator, which asks the kernel for its memory.
- **Every read is bounded.** A table lies after its own directory and inside the file; a fixed
  field is read only when the table's *declared* length covers it; variable arrays stay inside
  their own table; every outline's `end_pts` strictly increase and stay below `n_points`
  (`src/sfnt.cyr`, "Font files are untrusted input"; CHANGELOG 0.3.11). A lying `loca`, a
  short `hmtx`, an offset past `len` answer nothing, with the reason on the handle.
- **Caps are refusals, and a composite's cap is a budget.** 4,096 points / 4,096 contours per
  outline in every loader, 64 glyph loads / 16,384 decoded points / 2,131,968 units
  of `gvar` work (an axis or a point of a tuple each, or a point number it names past those) per `rekha_load_glyph`, nesting depth 5, no
  cycles; the hint machine takes at most 8,192 stack / storage slots, 4,096 functions, 256
  instruction defs, 16,384 control values, 4,096 zone points, and runs at most 1,000,000
  steps for `fpgm`, as many for `prep`, and as many for one glyph load, whatever its components — a step is an
  instruction, one that a branch or a definition skips, a point or slot that one walks, or 8 values that one
  pushes (1.2.6) — at a `CALL` depth of 64; a CFF or CFF2 DICT is read to 65,536 bytes, and a variation store's
  subtables may name 1,048,576 region indexes more than it has bytes (1.2.6); a WOFF may inflate at most 1,032:1, a
  WOFF2 exactly what its header declares and never past 64 MB inflated or rebuilt (FreeType's
  `MAX_SFNT_SIZE`; 1.1.2) (both through sankoch's `*_decompress_capped`); one
  `rekha_font_open` validates at most 1,048,576 `cmap` entries more than the table has bytes (1.2.0). A
  tripped cap yields an empty glyph, never a partial one ([ADR 0002](docs/adr/0002-refuse-dont-guess.md)).
  Fan-out was the finding that motivated the budget: a 288-byte font that asked for 96 MB.
- **Allocation never faults.** Every allocation goes through the consumer's `sd_alloc` hook
  ([ADR 0001](docs/adr/0001-the-sadish-seam-and-sd-alloc.md)); a hook that refuses makes the
  call return 0 or an empty path — every `sd_alloc` and every `sd_path_*` status is checked.
- **Refuse, don't guess.** Malformed input produces a sentinel and a `RekhaErrCode`, never a
  plausible wrong glyph; a refused glyph program draws unhinted, never partially hinted.
- **The bundle is private.** Since 0.9.0 a consumer can reach only the documented surface; an
  internal reached by name is a compile error ([ADR 0009](docs/adr/0009-the-freeze.md)).

### Out of scope

- The consumer's `sd_alloc` hook and what it hands back; sadish's rasterizer; the kernel path
  that serves `fonts/face_data.cyr` (agnos verifies the FNV-1a before exposing it).
- sankoch's decoders themselves (their own `SECURITY.md`); rekha caps what they may write.
- Denial of service by *legitimate* size: a 4,096-point glyph, 1,000,000 steps of bytecode (up to 0.4 s), a
  `gvar` record that spends its whole budget (about 0.1 s a load), or a WOFF2 that inflates to its 64 MB (224 bytes
  can, and take seconds to open) is what the caps permit, by design.
- Timing side channels: font parsing is not a secret-dependent computation.

## Evidence

- **1.2.6** ([the P(-1) dossier](docs/audit/2026-12-24-1.2.6-p-1.md)): no read or write out of bounds was found, over
  61,600 mutants of real fonts at a guard page and 27,600 damaged WOFF2 files. Denials of service were, in every 1.x
  release: a 328 KB font whose variation store took 16.6 s to open; one of 8.8 KB whose font program ran 34 s without
  touching the hint machine's budget, and one of 2 KB whose glyph of 63 components had that budget 63 times, 14 s; and
  one of 119 KB that took 2.4 s a hinted glyph. Each is bounded above now.
- **1.2.0** ([CHANGELOG](CHANGELOG.md)): a denial of service in **1.1.2 and 1.1.3**, found by the review of
  the format 14 reader — a 764 KB font whose 65,535 `cmap` records name one table took 52 s to open.
  Fixed with the `cmap` budget above; no real face's chosen map moved.
- **1.1.2** ([the P(-1) dossier](docs/audit/2026-10-30-1.1.2-p-1.md)): three out-of-bounds reads
  reachable from a font alone — CFF FDSelect, a short STAT, and the WOFF2 `hmtx` transform reading
  `loca` past its end — plus 21 MEDIUM, 39 LOW and 6 INFO findings. Each is fixed with a
  mutation-checked test, corrected in the docs, or recorded as a divergence from FreeType, and
  every new refusal was swept against the host's 2,155 faces before it landed.
- **0.3.11** (CHANGELOG): four out-of-bounds reads reachable from `rekha_char_to_sdpath` with a
  font `rekha_font_open` accepts — each proven by a sentinel differential, then forced to fault
  at a guard page — and the composite fan-out bound; 88 raw findings across eight audit lenses,
  a second fresh review, 223 single-edit mutants.
- **`programs/hostile_test.cyr`**, in CI on every push: one crafted font per audit class, a
  seeded 120-mutant sweep over the embedded face (undone byte by byte and re-verified), and an
  A/B sentinel differential across the allocation seam (a 4,096-byte redzone, 256 sentinel
  bytes around every font, two fill patterns, an FNV-1a digest per sweep — a one-byte overread
  changes the digest); since 0.8.2 every gid is also hinted (238,294 hinted loads over the
  mutants at 1.1.2, a refused mutant answering 0 and an empty view, never a fault).
- **`programs/mutate_test.cyr`** (1.1.2), in CI on every push: the same differential carried past
  the TrueType face to eleven seeds built in code — a CFF face, the same under the Expert charset (1.2.4), a CFF2
  variable face, the same with no variation store but its own (1.3.1), a `gvar` / HVAR / MVAR / GPOS / GDEF face with
  hinting tables, the same with `vmtx` and no HVAR (1.3.0) and an `avar` 2.0 whose store moves its axis (1.3.1), the
  first of those two as a stored and a zlib WOFF,
  as a WOFF2 with glyf / loca / hmtx transformed and as one with hmtx alone (1.2.6), and the CFF face as a
  Brotli WOFF2 — 1,000 mutants each,
  aimed at the fields the builders mark, with a sentinel gap after every table and every pool
  block so a read past either end shows. Its first run found a 685-byte WOFF2 asking for 21 MB,
  now capped at FreeType's 64 MB. Both loops also sweep every mutant once more under the stdlib's
  `poison_alloc` (32-byte redzones around every block rekha allocates, checked after the sweep),
  so a WRITE past a block — which a read differential cannot see — stops the run with exit 86.
- **0.8.2's dev-host sweep**: the 25 unit fonts under a full single-byte and u16 mutation of
  every offset, ~85 M checks under a guard-page allocator with canaries; 75,000 random glyph
  programs through the composite loader; 400 face mutants; all 1,750 host TTFs — 0 faults,
  0 canary writes, 0 broken refusal invariants.

The audit records are in [`docs/audit/`](docs/audit/); before 1.1.2 the record is the CHANGELOG, release by
release, with the measurement each claim rests on.

## Supported versions

| version | status |
|---|---|
| 1.x, and 0.9.x | security fixes, in a patch release with a CHANGELOG entry; 0.9.x → 1.0.0 → 1.x is a drop-in (`docs/api/surface.txt` only gains names) |
| 0.8.x and below | not supported — the API is frozen at 0.9.0; move to 1.x |

A fix never changes a documented answer (`docs/api/README.md`, the stability promise); where
a fix must refuse an input a release accepted, the CHANGELOG says which.

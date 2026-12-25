# Contributing to rekha

rekha is the AGNOS scalable-typography library: pure Cyrius, TrueType / OpenType in, sadish
paths out. Its API is **frozen** since 0.9.0 and promised for 1.x since 1.0.0
([`docs/api/`](docs/api/README.md)); read the promise before touching anything a consumer can
call. In 1.x a change to the surface is an ADDITION, never anything else.

## Toolchain

- cyrius **6.7.24**, pinned in `cyrius.cyml` (`[package] cyrius`); consumers need 6.6.6+ for the
  visibility keywords ([ADR 0009](docs/adr/0009-the-freeze.md)), and the sidecars are what
  6.6.18's compile-verify proves ([ADR 0010](docs/adr/0010-the-zero-leaf-sidecar.md)).
  `cyrius --version` first. A pin move updates `scripts/ci-install-cyrius.sh`'s hashes in the
  same commit.
- sadish at the tag `[deps.sadish]` pins (0.12.1); `cyrius deps` vendors it into `lib/`. A local
  `path = "../sadish"` beside the tag is used only under `CYRIUS_LOCAL=1` (cyrius 6.7.6+) and is
  never committed.
- python3 for the scripts under `scripts/` (no third-party modules for the ones `ci.yml` runs). The
  comparisons with FreeType and fontTools need three pinned downloads: *The reference comparisons*, below.

## Build and test

```bash
cyrius deps                                            # once; vendors lib/
cyrius build programs/smoke.cyr build/rekha-smoke      # the include chain compiles
cyrius build programs/hint_test.cyr build/hint_test && ./build/hint_test   # any suite, the same way
```

Every `programs/*_test.cyr` self-checks and exits non-zero on failure; CI builds and runs all of
them under `CYRIUS_DCE=0` and `1` and fails on any build-log warning.
`python3 scripts/branch_cov.py --list` says which branches of `src/` none of them takes. ⚠ **`cyrius build`
rewrites `cyrius.lock`** (it re-resolves and rehashes `lib/`): run `git checkout cyrius.lock`
after building, and regenerate the lock only through `rm -rf lib && cyrius deps`. ⚠ When a
`[deps.*]` tag moves, delete the lock too (`rm -rf lib cyrius.lock && cyrius deps`): cyrius keeps
the old tag's `commit` row beside the new one, fail-closed, and `--locked` accepts it. From cyrius
6.7.12 the resolve prints `note: cyrius.lock keeps <dep>@<tag>'s pin …`, and CI's lock gate fails on
that note (1.1.1). CHANGELOG 1.1.0, 1.1.1.

## The gates, in CI order

`.github/workflows/ci.yml` is the list; the local mirror is the same commands in a shell loop.

1. `cyrius.lock` equals a clean resolve: `cyrius deps --locked` (writes nothing, names each
   difference), then `cyrius deps` (failing on a `cyrius.lock keeps …'s pin` note), then
   `git diff --exit-code -- cyrius.lock`.
2. `cyrius lint <file> --strict` on every `src/` and `programs/` file: no `warn`, no untracked
   `deferral`. The deferral words (`TODO`, `FIXME`, `XXX`, "for now", "not yet", "later",
   "out of scope", …) fail unless the line carries a tracking pointer (`docs/…`, `CHANGELOG`,
   the roadmap, a `vX.Y`).
3. Formatting: `cyrius fmt <file>` **in place**, then `git diff --exit-code`. ⛔ `cyrius fmt
   --check` was a false negative on 6.6.6; do not gate on its exit code.
4. `cyrius vet programs/smoke.cyr`.
5. `cyrius distlib --check` — `dist/` matches `src/`; regenerate with `cyrius distlib --all`
   (a bare `distlib` leaves the WOFF profile stale) and commit `dist/`.
6. **The freeze**: `python3 scripts/api_surface.py --check` (it also holds the pages of `docs/api/` to the source's
   signatures, values and lines, and the library to the outside functions it may call), then a probe that includes each
   bundle and names three internals must fail to build with `is private to its file`.
7. The published sidecars are pinned: there is no `dist/rekha.deps` (the base bundle needs no
   leaf), and `dist/rekha-woff.deps` is `sankoch` (1.1.0; it was `string` + `sankoch` through
   1.0.0, CHANGELOG 1.1.0). Changing either is a release
   decision with a CHANGELOG line.
8. The generated modules match a fresh regeneration: `fonts/face_data.cyr`
   (`scripts/face2cyr.py`), the vector modules under `programs/`.
9. Build and run every suite, both DCE modes; ELF checks; cross-target link checks
   (`--aarch64`, `--agnos`); the syscall allowlist scan; the docs job (`VERSION`, the
   CHANGELOG heading, README's `Version:` line, the required files).

## The reference comparisons

`.github/workflows/differentials.yml` holds rekha against FreeType 2.14.3, HarfBuzz and fontTools, over
fonts it builds and 32 it downloads, everything pinned by hash ([ADR 0011](docs/adr/0011-the-pinned-reference-comparisons.md)).
It runs weekly and on a push to `main` that touches something it reads. By hand, the same way:

```bash
bash scripts/ci-build-freetype.sh     # FreeType 2.14.3 under build/; needs a C compiler, make, curl, xz
```

```bash
python3 -m venv build/venv && build/venv/bin/pip install --require-hashes -r scripts/requirements-differentials.txt
```

```bash
PYTHON=build/venv/bin/python bash scripts/ci-differentials.sh     # or one group or check: corpus-kern
```

⛔ **A check passes on exit 0 AND its exact totals**, `scripts/differentials.expected`. When a change is
meant to move one, the new line goes in that file in the same commit, with the reason in the CHANGELOG.
Run it before a release that touches a reader or the hint machine; the scripts also take a font directory,
or with no argument sweep the machine's own fonts.

## Rules

- **Every claim carries evidence.** A number in a doc or a comment has a `path:line`, a grep,
  or the measurement that produced it; a differential says what it was run against and how
  many loads differed. "Should work" is not a sentence rekha writes.
- **Refuse, don't guess** ([ADR 0002](docs/adr/0002-refuse-dont-guess.md)). A new reader that
  meets a malformed input answers its family's sentinel and records a code; it never clamps
  into a plausible answer.
- **Allocate through the seam only** — `sd_alloc`, never the stdlib — and check every status
  ([ADR 0001](docs/adr/0001-the-sadish-seam-and-sd-alloc.md)). Readers allocate 0 B.
- **No syscall in library code**, no stdlib include outside `src/lib.cyr`
  ([ADR 0003](docs/adr/0003-the-one-leaf-sidecar.md)), and no stdlib call in a base module —
  the first one would give `dist/rekha.cyr` a sidecar again ([ADR 0010](docs/adr/0010-the-zero-leaf-sidecar.md)).
- **Never paste FreeType's text.** Cite `ref2143/<file>:<line>` in a comment; write the rule in
  your own words. The reference sources are fetched per session, never committed.
- **Cyrius as rekha writes it**: `0 - x`, never `-x`; `>>` is logical, use `sd_asr` on anything
  signed; `/` truncates toward zero; six flat precedence tiers — parenthesise; a bare `!` is
  dropped by the lexer; a function falling off its end returns garbage; 120-byte lines.
- **One change per commit**, tests run after every change, the lock restored.

## Changing the public surface

The surface is what `public fn` / `public var` declare in `src/` under a `# @public` comment,
listed in [`docs/api/surface.txt`](docs/api/surface.txt).

- **Adding** a function or constant: `public fn` + a `# @public —` doc comment stating the
  answer, the units, the sentinel and the code, and what it allocates; an entry on the right
  `docs/api/` page (a `### \`name(...)\`` heading; a constant as a heading or a table row);
  `python3 scripts/api_surface.py --update`; `cyrius distlib --all`; a CHANGELOG line. Additions
  are minor releases.
- **Removing, renaming, or changing a documented answer**: a major version. Not in 1.x.
- **Internals** (everything without `public`) change freely; the tests reach them through the
  `src/` chain, consumers cannot.
- A fix to an answer that was measured wrong is a patch release, with the measurement.

## Releasing

`VERSION`, the CHANGELOG entry (`## [X.Y.Z] - date — title`, with the measurements), README's
`Version:` line and its tables, the roadmap (a finished item leaves it), `cyrius distlib --all`,
the lock regenerated, the local mirror green, then a commit whose subject is the CHANGELOG
title. The commit is the user's; the tag follows it.

## License

GPL-3.0-only. The embedded face is SIL OFL 1.1 and its licence file travels with the bytes.

# 0011 — The reference comparisons run on pinned downloads, in a workflow of their own

**Status**: Accepted
**Date**: 2026-12-24 (1.2.1)

## Context

rekha's evidence is agreement with other people's code: FreeType, fontTools. Through 1.2.0 those
comparisons ran by hand on the development host, against whatever it had installed. Two things
followed. The host moved to FreeType 2.15.0 on 2026-10-16, `scripts/ftshim.py` refuses anything but
2.14.x (ADR 0007), and from then on the hinting sweeps ran nowhere, over 1.1.2's 85 changed lines of
`src/hint.cyr` included. And the font sweeps read `/usr/share/fonts`, so their counts could not be
repeated on another machine; the CFF and `cmap` ones were never committed at all.

## Decision

`.github/workflows/differentials.yml` runs `scripts/ci-differentials.sh`, and everything it compares
against is pinned by sha256 in this repository:

- **FreeType 2.14.3**, built from its release tarball by `scripts/ci-build-freetype.sh`, never a
  distribution's package. `scripts/ftlib.py` finds that build on any machine.
- **fontTools and brotli**, and since 1.2.5 **HarfBuzz** through `uharfbuzz`, for `kern` format 2, which
  neither FreeType nor fontTools reads: `scripts/requirements-differentials.txt`, installed with
  `--require-hashes`.
- **27 fonts, 11 MB** (28 since 1.2.5; 32 since 1.2.6, four of them variable; 34 and 15 MB since 1.3.1, two with an `avar` 2.0), `scripts/corpus.txt`: digest, licence, and a URL that names a commit or a
  published version. They are downloaded, not committed.

A check passes when it exits 0 **and** prints the exact totals `scripts/differentials.expected` gives
it. The workflow gates neither a pull request nor a release.

## Consequences

- **Positive** — the inputs cannot move, so a changed total is a change in rekha, in a script or in a
  pin. A script that skips every font, which exits 0, fails.
- **Positive** — anyone can run it: three commands, about two minutes, no fonts of their own.
- **Negative** — a deliberate change to a total means editing `differentials.expected` in the same
  commit. That is the review.
- **Negative** — a URL can go away. The digest still says which file it was; the weekly run is what
  notices.
- **Neutral** — 32 fonts are not 2,000. The sweeps over an installed set stay, by hand, for a release
  that changes a reader, and a new refusal is still measured against them first.

## Alternatives considered

- **Commit the fonts**: every licence allows it (OFL 1.1, UFL 1.0, Bitstream Vera), but each clone and
  every consumer resolving rekha at a tag would carry 11 MB for a comparison they never run. Rejected.
- **The runner's own FreeType and fonts**: `ubuntu-latest` packages 2.14.2 today and 2.13.2 before
  that. The reference would change under the vectors, which is what happened to the host. Rejected.
- **Steps in `ci.yml`**: a font host's outage would then block a release it says nothing about. Rejected.
- **LastResort** (it maps all 1,114,112 characters): 9 MB for one `cmap` shape. Not taken; the shape is
  in `programs/cmap_fmt_test.cyr`.

#!/usr/bin/env bash
# ci-build-freetype.sh — build the FreeType rekha's oracles are pinned to, VERIFIED (1.2.1).
#
#     bash scripts/ci-build-freetype.sh [prefix]      # default prefix: build/freetype-2.14.3
#
# The hinting vectors were recorded on FreeType 2.14.3 and scripts/ftshim.py refuses any other
# minor (ADR 0007). No host can be counted on to have it: Ubuntu 24.04 packages 2.13.2, 26.04 2.14.2,
# and the development host moved to 2.15.0 on 2026-10-16, after 1.0.0 and before 1.1.0: from then to
# 1.2.1 the hinting sweeps ran NOWHERE, 1.1.2's changes to src/hint.cyr included.
# This script makes the reference a build anyone can repeat; scripts/ftlib.py then finds it under
# build/ with nothing to set.
#
# The tarball must match the sha256 COMMITTED below, whichever host served it. An unknown version
# fails closed, as scripts/ci-install-cyrius.sh does. Needs a C compiler, make, curl, tar and xz.
set -euo pipefail

version=2.14.3
# 2.14.3, measured 2026-12-24 (rekha 1.2.1): download.savannah.gnu.org and downloads.sourceforge.net
# served byte-equal files, and the release's detached signature verified against
# E30674707856409FF1948010BE6C3AAC63AD8E3F (Werner Lemberg <wl@gnu.org>, the fingerprint Arch's
# freetype2 package pins) and was BAD on a copy with one byte changed.
want=36bc4f1cc413335368ee656c42afca65c5a3987e8768cc28cf11ba775e785a5f

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
prefix="$(realpath -m "${1:-$repo/build/freetype-$version}")"
lib="$prefix/lib/libfreetype.so.6"

if [ -e "$lib" ] && [ "$(cat "$prefix/.rekha-pin" 2>/dev/null)" = "$want" ]; then
    echo "FreeType $version is already built at $prefix"
    exit 0
fi

work="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/freetype-build.XXXXXX")"
trap 'rm -rf "$work"' EXIT
tarball="$work/freetype-$version.tar.xz"

got=""
for url in \
    "https://download.savannah.gnu.org/releases/freetype/freetype-$version.tar.xz" \
    "https://downloads.sourceforge.net/project/freetype/freetype2/$version/freetype-$version.tar.xz"; do
    # Both redirect to mirrors; the hash, not the host, is what is trusted.
    if ! curl --proto '=https' --proto-redir '=https' --tlsv1.2 -sSfL --retry 3 --retry-delay 2 \
         --max-time 120 -o "$tarball" "$url"; then
        echo "ci-build-freetype: no answer from $url" >&2
        continue
    fi
    got="$(sha256sum "$tarball")"
    got="${got%% *}"
    [ "$got" = "$want" ] && break
    echo "ci-build-freetype: sha256 MISMATCH from $url" >&2
    echo "  want $want" >&2
    echo "  got  $got" >&2
done
if [ "$got" != "$want" ]; then
    echo "ci-build-freetype: no verified FreeType $version tarball" >&2
    exit 1
fi
echo "verified freetype-$version.tar.xz  sha256 $got"

tar xJf "$tarball" -C "$work"
# Nothing optional: no compression, PNG or HarfBuzz library decides what the oracle answers.
(
    cd "$work/freetype-$version"
    ./configure --prefix="$prefix" --enable-shared --disable-static --without-zlib --without-bzip2 \
        --without-png --without-harfbuzz --without-brotli
    make -j"$(nproc)"
    make install
) > "$work/build.log" 2>&1 || { tail -40 "$work/build.log" >&2; exit 1; }
[ -e "$lib" ] || { echo "ci-build-freetype: $lib missing after the build" >&2; exit 1; }
echo "$want" > "$prefix/.rekha-pin"
echo "FreeType $version built at $prefix"

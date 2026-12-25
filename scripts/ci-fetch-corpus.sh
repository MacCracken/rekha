#!/usr/bin/env bash
# ci-fetch-corpus.sh — download the fonts scripts/corpus.txt pins, VERIFIED (1.2.1).
#
#     bash scripts/ci-fetch-corpus.sh [dir]      # default dir: build/corpus
#
# A file already there with the right sha256 is kept. A file that is not in the list is an error, not
# something to delete: the comparisons read the whole directory, so a stray font would move their totals.
#
# raw.githubusercontent.com answers 503 for minutes at a time, so a font it does not give is asked of jsDelivr, which
# serves the same commit of the same repository (1.2.6). Wherever it came from, the digest decides.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dir="${1:-$repo/build/corpus}"
mkdir -p "$dir"

digest() { local d; d="$(sha256sum "$1")"; echo "${d%% *}"; }
get() {
    curl --proto '=https' --proto-redir '=https' --tlsv1.2 -sSfL --retry 3 --retry-delay 2 --max-time 120 -o "$1" "$2"
}
mirror() {
    sed -E 's|^https://raw\.githubusercontent\.com/([^/]+/[^/]+)/([0-9a-f]{40})/|https://cdn.jsdelivr.net/gh/\1@\2/|' <<< "$1"
}

declare -A listed=()
kept=0
fetched=0
while read -r want licence url; do
    case "$want" in '' | '#'*) continue ;; esac
    name="${url##*/}"
    [ -z "${listed[$name]:-}" ] || { echo "ci-fetch-corpus: two entries named $name" >&2; exit 1; }
    listed[$name]="$licence"
    file="$dir/$name"
    if [ -e "$file" ] && [ "$(digest "$file")" = "$want" ]; then
        kept=$((kept + 1))
        continue
    fi
    if ! get "$file.part" "$url"; then
        other="$(mirror "$url")"
        if [ "$other" = "$url" ] || ! get "$file.part" "$other"; then
            rm -f "$file.part"
            echo "ci-fetch-corpus: cannot download $url" >&2
            exit 1
        fi
        echo "ci-fetch-corpus: $name came from $other" >&2
    fi
    got="$(digest "$file.part")"
    if [ "$got" != "$want" ]; then
        rm -f "$file.part"
        echo "ci-fetch-corpus: sha256 MISMATCH for $url" >&2
        echo "  want $want" >&2
        echo "  got  $got" >&2
        exit 1
    fi
    mv "$file.part" "$file"
    fetched=$((fetched + 1))
done < "$repo/scripts/corpus.txt"

for file in "$dir"/*; do
    name="${file##*/}"
    [ -n "${listed[$name]:-}" ] || { echo "ci-fetch-corpus: $file is not in scripts/corpus.txt; move it away" >&2; exit 1; }
done
echo "$dir: $fetched downloaded, $kept already there"
echo "corpus: ${#listed[@]} fonts verified"

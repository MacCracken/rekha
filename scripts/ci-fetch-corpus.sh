#!/usr/bin/env bash
# ci-fetch-corpus.sh — download the fonts scripts/corpus.txt pins, VERIFIED (1.2.1).
#
#     bash scripts/ci-fetch-corpus.sh [dir]      # default dir: build/corpus
#
# A file already there with the right sha256 is kept. A file that is not in the list is an error, not
# something to delete: the comparisons read the whole directory, so a stray font would move their totals.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dir="${1:-$repo/build/corpus}"
mkdir -p "$dir"

digest() { local d; d="$(sha256sum "$1")"; echo "${d%% *}"; }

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
    curl --proto '=https' --proto-redir '=https' --tlsv1.2 -sSfL --retry 3 --retry-delay 2 --max-time 120 \
        -o "$file.part" "$url"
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

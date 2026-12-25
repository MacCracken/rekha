#!/usr/bin/env bash
# ci-differentials.sh — rekha against the libraries other people wrote, from pinned inputs (1.2.1).
#
#     bash scripts/ci-differentials.sh [built|hinting|corpus|<check> ...]     # default: the three groups
#
# Run by .github/workflows/differentials.yml, and by hand the same way. It needs, once:
#     bash scripts/ci-build-freetype.sh       # FreeType 2.14.3, under build/
#     bash scripts/ci-fetch-corpus.sh         # the fonts of scripts/corpus.txt, under build/ (corpus)
#     python3 -m pip install --require-hashes -r scripts/requirements-differentials.txt
# PYTHON names another interpreter, a virtual environment's for one.
#
#   built    fonts the scripts build themselves, against fontTools, FreeType for cff-rare,
#            cmap-formats, resolved and avar2, and HarfBuzz for kern-format2, resolved and avar2
#   hinting  the committed vectors regenerated from FreeType and compared byte for byte, and every glyph of
#            the embedded face at ten sizes
#   corpus   the pinned fonts: characters, outlines, hinting, WOFF2, kerning, the resolved metrics, where avar
#            puts the axes; variation sequences, there and in the fonts scripts/uvs_diff.py builds and breaks
#
# ⛔ EXIT 0 IS NOT ENOUGH TO PASS. Several of these scripts skip a font they cannot parse, and a run that
# compared nothing has no mismatches either. Every input is pinned, so the totals are known: each check
# must exit 0 AND print every line scripts/differentials.expected gives it, exactly. When a change is
# meant to move a total, the new line is in the log this prints; review it and commit it there.
#
# ⚠ One run at a time per checkout: the checks build their dumpers under build/. The workflow gives each
# group a job of its own; a second run beside this one needs a second copy of the tree.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

python="${PYTHON:-python3}"
expected=scripts/differentials.expected
corpus=build/corpus
logs=build/differentials
mkdir -p "$logs"
want=" ${*:-built hinting corpus} "
known=" built hinting corpus "
group=""
failed=()
passed=0

wanted() { [[ "$want" == *" $1 "* ]]; }

check() { # check <name> <command...>
    local name="$1" log="$logs/$1.log" rc=0 wrong=0 lines=0 line start="$SECONDS"
    shift
    known="$known$name "
    wanted "$group" || wanted "$name" || return 0
    "$@" > "$log" 2>&1 || rc=$?
    [ "$rc" -eq 0 ] || { echo "  exit status $rc"; wrong=1; }
    while IFS= read -r line; do
        lines=$((lines + 1))
        grep -Fxq -- "$line" "$log" || { echo "  not printed: $line"; wrong=1; }
    done < <(sed -n "s/^$name: //p" "$expected")
    [ "$lines" -gt 0 ] || { echo "  no line for '$name' in $expected"; wrong=1; }
    if [ "$wrong" -ne 0 ]; then
        echo "FAIL $name, $((SECONDS - start)) s ($*); the end of $log:"
        tail -40 "$log" | sed 's/^/    /'
        failed+=("$name")
    else
        echo "ok   $name, $((SECONDS - start)) s, $lines totals"
        passed=$((passed + 1))
    fi
}

regenerate() { # regenerate <script> <committed module>
    "$python" "scripts/$1" emit "$logs/regenerated.cyr" || return 1
    if ! cmp "$2" "$logs/regenerated.cyr"; then
        echo "$2 is not what scripts/$1 emits. Run: python3 scripts/$1 emit $2"
        return 1
    fi
    echo "$2 is what the reference answers"
}

group=built
check cff2-blend "$python" scripts/cff2_wide_diff.py
check cff-fontmatrix "$python" scripts/cff_fontmatrix_diff.py
check cff-stdenc "$python" scripts/cff_stdenc.py verify
check cff-rare "$python" scripts/cff_rare_diff.py
check metrics-var "$python" scripts/metrics_var_diff.py
check cmap-formats "$python" scripts/cmap_fmt_diff.py
check kern-format2 "$python" scripts/kern_f2_diff.py
check resolved "$python" scripts/resolved_diff.py
check avar2 "$python" scripts/avar2_diff.py

group=hinting
check hint-unit-vectors regenerate hint_unit_vectors.py programs/hint_unit_vectors.cyr
check hint-glyph-vectors regenerate hint_glyph_vectors.py programs/hint_glyph_vectors.cyr
check hint-prep "$python" scripts/hint_prep_xcheck.py
check hint-selftest "$python" scripts/hint_glyph_diff.py selftest
check hint-face "$python" scripts/hint_glyph_diff.py sweep

group=corpus
check corpus-fonts bash scripts/ci-fetch-corpus.sh
check corpus-outlines "$python" scripts/outline_diff.py "$corpus"
check corpus-hinting "$python" scripts/hint_glyph_diff.py corpus "$corpus" --ppems 9,12,13,20 --strict
check corpus-woff2 "$python" scripts/woff2_diff.py "$corpus"
check corpus-kern "$python" scripts/kern_diff.py "$corpus"
check corpus-kern-f2 "$python" scripts/kern_f2_diff.py "$corpus"
check corpus-gpos "$python" scripts/gpos_kern_diff.py "$corpus"
check corpus-uvs "$python" scripts/uvs_diff.py "$corpus"
check corpus-resolved "$python" scripts/resolved_diff.py "$corpus"
check corpus-avar2 "$python" scripts/avar2_diff.py "$corpus"

for name in $want; do
    [[ "$known" == *" $name "* ]] || failed+=("no-such-check:$name")
done
# an expectation no check above claims is one nobody compares: a check renamed or removed, or a misspelt line
while IFS= read -r name; do
    [[ "$known" == *" $name "* ]] || failed+=("unclaimed-expectation:$name")
done < <(sed -n 's/^\([^#:][^:]*\): .*/\1/p' "$expected" | sort -u)
echo "$passed passed, ${#failed[@]} failed${failed[*]:+: ${failed[*]}}"
[ "${#failed[@]}" -eq 0 ] && [ "$passed" -gt 0 ]

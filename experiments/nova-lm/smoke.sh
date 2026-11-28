#!/usr/bin/env bash
# Run against a fresh external lab directory: smoke.sh LAB REPLAY SHARED MODULE MODEL
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
lab=$1 replay=$2 shared=$3 module=$4 model=$5
mkdir -- "$lab"
printf '%s\n' '---' 'name: sbzr_fixture' 'version: "1"' '...' \
    $'我爱喝水\tzzzzzzzz\t100' $'我碍合税\tzzzzzzzz\t10000' > "$lab/fixture.yaml"
for variant in off on fallback; do
    opts=()
    if [[ $variant != off ]]; then
        opts=(--library "$module" --model "$model")
    fi
    python3 "$here/stage.py" "$lab/$variant" --dictionary "$lab/fixture.yaml" "${opts[@]}"
    if [[ $variant == fallback ]]; then
        printf '\npatch:\n  sbzr_nova/library: "/nonexistent/sbzr_nova_native.so"\n' > "$lab/$variant/sbzr_nova.custom.yaml"
    fi
    rime_deployer --build "$lab/$variant" "$shared" "$lab/$variant/build" > "$lab/$variant.log" 2>&1
    printf 'zzzzzzzz\nsrfa\n@jp\n' | "$replay" "$lab/$variant" "$shared" sbzr_nova > "$lab/$variant.tsv"
    want=我碍合税
    if [[ $variant == on ]]; then want=我爱喝水; fi
    awk -F '\t' -v want="$want" '
        NR == 1 { if ($1 != "zzzzzzzz" || $3 != want) exit 1 }
        NR == 2 { if ($1 != "srfa" || $3 != "算法") exit 1 }
        NR == 3 { if ($1 != "@jp" || $2 != "jaroomaji" || $3 != "sbzr") exit 1 }
        END { if (NR != 3) exit 1 }
    ' "$lab/$variant.tsv"
done
printf 'PASS: actual model promotion, short-code stability, missing-module fallback, Japanese round trip\n'

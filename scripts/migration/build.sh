#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
out=build/migration
ws=../Warspite
mkdir -p "$out/bootstrap"
git -C "$ws" archive 7de0b949540564188ad6406ad62866a3cda06def src >"$out/source.tar"
tar xf "$out/source.tar" -C "$out/bootstrap"
/usr/bin/clang++ -std=c++23 "$out/bootstrap/src/compiler/main.cpp" -o "$out/trusted"
candidate=build/history/compiler/warspite
for source in "$ws/examples/scores.ws" ../victorios/tools/benchmark-ratios.ws \
    ../Orion/projects/workbench/Rim.ws ../Centurion/tools/conformance-totals.ws \
    scripts/migration/decision.ws build/history/report.ws
do
    name=$(basename "$source" .ws)
    for target in js bc
    do
        ext=mjs
        if test "$target" = bc; then ext=wsbc; fi
        "$out/trusted" --target="$target" "$source" >"$out/$name.reference.$ext"
        "$candidate" --target="$target" "$source" >"$out/$name.$ext"
        cmp "$out/$name.reference.$ext" "$out/$name.$ext"
    done
done

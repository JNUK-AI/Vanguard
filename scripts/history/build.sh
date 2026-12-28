#!/bin/sh
# Build the report without modifying the sibling worktrees.
set -eu
cd "$(dirname "$0")/../.."
ws=${WARSPITE_DIR:-../Warspite}
json=${VICTORIOS_JSON_DIR:-../victorios/userspace/libs/json}
out=build/history
export CCACHE_DIR="${CCACHE_DIR:-$PWD/build/ccache}"
mkdir -p "$out"
cmake -S "$ws" -B "$out/compiler" -DCMAKE_BUILD_TYPE=Debug >/dev/null
cmake --build "$out/compiler" --target warspite
cat "$ws/examples/history.ws" scripts/history/report.ws >"$out/report.ws"
"$out/compiler/warspite" "$out/report.ws" >"$out/report.mjs"
cp "$ws/examples/history-host.mjs" "$out/history-host.mjs"
"${CXX:-c++}" -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -I"$json/include" \
    "$ws/examples/history-json.cpp" "$json/src/Parser.cpp" "$json/src/Value.cpp" \
    "$json/src/Serializer.cpp" -o "$out/history-json"
lib=${VICTORIOS_WSBC_DIR:-../victorios/userspace/libs/wsbc}
"$out/compiler/warspite" --target=bc "$out/report.ws" >"$out/report.wsbc"
cmake -S "$lib" -B "$out/runtime" -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build "$out/runtime" --target wsbc
"${CXX:-c++}" -std=c++23 -O2 -Wall -Wextra -Wpedantic -Werror -ffp-contract=off \
    -I"$lib/include" -I"$lib/src" scripts/history/bridge.cpp "$out/runtime/libwsbc.a" -o "$out/bridge"

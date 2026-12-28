#!/bin/sh
# Assemble a disposable host from the dynamic dependencies and explicit test artefacts.
set -eu
cd "$(dirname "$0")/../.."
for backend in native js; do
    set -- --unshare-all --die-with-parent --clearenv --proc /proc --dev /dev --tmpfs /tmp \
        --setenv WARSPITE_HISTORY_BACKEND "$backend" --ro-bind /usr/bin/node /node
    for lib in $(ldd /usr/bin/node build/history/bridge build/history/history-json |
        awk '/=> \// {print $3} /^[[:space:]]+\// {print $1}' | sort -u); do
        set -- "$@" --ro-bind "$lib" "$lib"
    done
    if test "$backend" = native; then
        files='build/history/bridge build/history/report.wsbc scripts/history/native.mjs scripts/history/relay.mjs'
    else
        files=build/history/report.mjs
    fi
    for file in $files build/history/history-json build/history/history-host.mjs scripts/history/run.mjs \
        scripts/migration/*.mjs build/migration/*.mjs data/migration/v1/*.json data/assurance-history/v1/*.json; do
        if test "$file" = build/migration/report.mjs || test "$file" = build/migration/report.reference.mjs; then continue; fi
        set -- "$@" --ro-bind "$file" "/app/$file"
    done
    echo "$backend"
    bwrap "$@" --chdir /app /node scripts/migration/history.mjs
    if test "$backend" = native; then bwrap "$@" --chdir /app /node scripts/migration/check.mjs; fi
done

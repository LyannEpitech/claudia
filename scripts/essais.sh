#!/usr/bin/env bash
# Toute la suite, en parallele. Avec --navigateur : aussi les pages dans Chrome.
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x $PY ] || PY=python3
[ "${1:-}" = --navigateur ] && export CLAUDIA_NAVIGATEUR=1
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; echec=0; declare -A P
for f in tests/test_*.py; do n=$(basename "$f" .py); $PY -m unittest "tests.$n" >"$D/$n" 2>&1 & P[$n]=$!; done
for n in "${!P[@]}"; do if wait "${P[$n]}"; then printf '%-16s %s\n' "$n" "$(grep -E '^Ran|^OK' "$D/$n" | tr '\n' ' ')"; else echec=1; echo "== $n"; cat "$D/$n"; fi; done
exit $echec

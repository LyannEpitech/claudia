#!/usr/bin/env bash
# Toute la suite, en parallele. Avec --navigateur : aussi les pages dans Chrome.
cd "$(dirname "$0")/.."
PY=.venv/bin/python; [ -x $PY ] || PY=python3
[ "${1:-}" = --navigateur ] && export CLAUDIA_NAVIGATEUR=1
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; echec=0; declare -A P
lance() { local n=$1; shift; $PY -m unittest "$@" >"$D/$n" 2>&1 & P[$n]=$!; }
for f in tests/test_*.py; do n=$(basename "$f" .py); [ "$n" = test_page ] || lance "$n" "tests.$n"; done
# Les pages sont les plus lentes : trois navigateurs a la fois
mapfile -t T < <($PY - <<'FIN'
import unittest
def plat(s):
    for x in s:
        if isinstance(x, unittest.TestSuite): yield from plat(x)
        else: print(x.id())
list(plat(unittest.defaultTestLoader.loadTestsFromName('tests.test_page')))
FIN
)
[ ${#T[@]} -gt 0 ] || { echo "aucun test de page trouvé"; echec=1; }
for g in 0 1 2; do L=(); for i in "${!T[@]}"; do [ $((i % 3)) = $g ] && L+=("${T[$i]}"); done; [ ${#L[@]} -eq 0 ] || lance "test_page_$((g + 1))" "${L[@]}"; done
for n in "${!P[@]}"; do if wait "${P[$n]}"; then printf '%-16s %s\n' "$n" "$(grep -E '^Ran|^OK' "$D/$n" | tr '\n' ' ')"; else echec=1; echo "== $n"; cat "$D/$n"; fi; done
exit $echec

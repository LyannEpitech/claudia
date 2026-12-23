#!/usr/bin/env bash
# Installe Claudia dans ce dossier. Rien n'est telecharge sans ton accord, et rien n'est installe dans le systeme.
set -euo pipefail
cd "$(dirname "$0")/.."

PY=$(command -v python3.14 || command -v python3.13 || command -v python3.12 || command -v python3 || true)
[ -n "$PY" ] && "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 12))' || { echo "Il faut Python 3.12 ou plus récent."; exit 1; }
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv || { rm -rf .venv; echo "Il manque le module venv. Sous Debian et Ubuntu : sudo apt install python3-venv"; exit 1; }
fi
.venv/bin/python -m claudia installer
mkdir -p "$HOME/.local/bin"
if [ -e "$HOME/.local/bin/claudia" ] && ! grep -q "claudia-assistante" "$HOME/.local/bin/claudia" 2>/dev/null; then
  echo "~/.local/bin/claudia existe déjà et ne vient pas d'ici : je n'y touche pas."
else
  printf '#!/bin/sh\n# claudia-assistante\ncd "%s" && exec .venv/bin/python -m claudia "$@"\n' "$PWD" > "$HOME/.local/bin/claudia"
  chmod +x "$HOME/.local/bin/claudia"
fi
.venv/bin/python -m claudia raccourci
.venv/bin/python -m claudia diagnostic || true
echo
echo "Pour commencer : claudia demarrer, puis claudia ouvrir"
command -v claudia >/dev/null || echo "(~/.local/bin n'est pas dans ton PATH : rouvre ta session, ou utilise .venv/bin/python -m claudia)"

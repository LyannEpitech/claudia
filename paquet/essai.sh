#!/usr/bin/env bash
# Essaie l'app construite comme une vraie personne : installe le paquet, s'en sert, le retire. Fait pour une machine jetable (CI).
set -euxo pipefail
[ "${CI:-}" = true ] || { echo "Ce script installe et retire un paquet du système : réservé à la CI."; exit 1; }
V=$1; D=$PWD/dist
sudo apt-get update -q
sudo apt-get install -y "$D/Claudia-Linux-x64.deb"
T=$(mktemp -d); cd "$T"
echo 'raise SystemExit("module du dossier courant")' | tee claudia.py > json.py   # le dossier courant ne doit pas compter
test "$(claudia --version)" = "$V"
claudia demarrer coeur; claudia etat
claudia installer voix
/opt/claudia/python/bin/python3 -Ps -c "
import os, faster_whisper
from claudia.voix.service import Parleur
Parleur()._piper()('Bonjour.', 'essai.wav'); assert os.path.getsize('essai.wav') > 10000"
sudo apt-get install -y -q desktop-file-utils >/dev/null; desktop-file-validate /usr/share/applications/claudia-assistante.desktop
# La fenetre WebKit s'ouvre et le dashboard s'y connecte
sudo apt-get install -y -q xvfb dbus-x11 >/dev/null
/opt/claudia/python/bin/python3 -Ps - <<'FIN' > url
from claudia import client
i = client.infos(); print(f"http://127.0.0.1:{i['port']}/?cle={i['cle']}")
FIN
CLAUDIA_URL=$(cat url) timeout 40 dbus-run-session xvfb-run -a /usr/bin/python3 -Es /opt/claudia/app/claudia/affichage/fenetre.py & F=$!
ok=; for _ in $(seq 60); do
  if ss -tnp state established "sport = :$(sed 's/.*:\([0-9]*\).*/\1/' url)" | grep -q 127.0.0.1; then ok=1; break; fi; sleep .5
done; [ -n "$ok" ]; kill $F || true
sudo apt-get remove -y claudia-assistante
! pgrep -f '^/opt/claudia/python' ; [ ! -e /opt/claudia/app/claudia/coeur.py ]; [ ! -e /usr/bin/claudia ]
# L'archive, dans un dossier avec une espace
mkdir "$T/mon dossier"; tar -xzf "$D/Claudia-Linux-x64.tar.gz" -C "$T/mon dossier"
test "$("$T/mon dossier/claudia/claudia" --version)" = "$V"
"$T/mon dossier/claudia/claudia" demarrer coeur; "$T/mon dossier/claudia/claudia" arreter

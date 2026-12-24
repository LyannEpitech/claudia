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
# L'app s'ouvre dans sa propre fenetre, le dashboard s'y connecte, et la rouvrir n'en ajoute pas
sudo apt-get install -y -q xvfb dbus-x11 xdotool imagemagick >/dev/null
cat > fenetre.sh <<'FIN'
set -euxo pipefail
F='^/usr/bin/python3 -Es /opt/claudia/app/'
claudia ouvrir
port=$(/opt/claudia/python/bin/python3 -Ps -c "from claudia import client; print(client.infos()['port'])")
ok=; for _ in $(seq 60); do
  if ss -tnp state established "dport = :$port" | grep -qi webkit; then ok=1; break; fi; sleep .5
done; [ -n "$ok" ]
claudia ouvrir aide; sleep 4
[ "$(pgrep -fc "$F")" = 1 ]
xdotool search --name 'Aide|Help' getwindowname
import -window root "$DIST/../fenetre-linux.png"
FIN
DIST=$D dbus-run-session xvfb-run -a -s '-screen 0 1400x900x24' bash fenetre.sh
sudo apt-get remove -y claudia-assistante
! pgrep -f '^/opt/claudia/python' ; ! pgrep -f '^/usr/bin/python3 -Es /opt/claudia' ; [ ! -e /opt/claudia/app/claudia/coeur.py ]; [ ! -e /usr/bin/claudia ]
# L'archive, dans un dossier avec une espace
mkdir "$T/mon dossier"; tar -xzf "$D/Claudia-Linux-x64.tar.gz" -C "$T/mon dossier"
test "$("$T/mon dossier/claudia/claudia" --version)" = "$V"
"$T/mon dossier/claudia/claudia" demarrer coeur; "$T/mon dossier/claudia/claudia" arreter

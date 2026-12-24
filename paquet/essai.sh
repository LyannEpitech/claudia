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
sudo apt-get install -y -q xvfb dbus-x11 xdotool imagemagick xterm >/dev/null
cat > fenetre.sh <<'FIN'
set -euxo pipefail
F='^/usr/bin/python3 -Es /opt/claudia/app/'
claudia arreter; claudia ouvrir   # le coeur doit connaitre cet ecran
port=$(/opt/claudia/python/bin/python3 -Ps -c "from claudia import client; print(client.infos()['port'])")
ok=; for _ in $(seq 60); do
  if ss -tnp state established "dport = :$port" | grep -qi webkit; then ok=1; break; fi; sleep .5
done; [ -n "$ok" ]
for _ in $(seq 40); do xdotool search --name 'Installation · Claudia' >/dev/null && break; sleep .5; done; sleep 2
import -window root "$DIST/../fenetre-linux.png"
claudia ouvrir aide; sleep 4
[ "$(pgrep -fc "$F")" = 1 ]
xdotool search --name 'Aide|Help' getwindowname
# Une machine sans Claude Code : l'installateur officiel le pose, Claudia le trouve et ouvre un terminal pour le compte
quel() { /opt/claudia/python/bin/python3 -Ps -c "from claudia.cerveau import claude; print(claude.programme())"; }
[ "$(quel)" = None ]
claudia installer claude
[ "$(quel)" = "$HOME/.local/bin/claude" ]
/opt/claudia/python/bin/python3 -Ps -c "
from claudia import client
r = client.demande('/api/diagnostic', delai=60)['L']; assert r[0]['ok'] and not r[1]['ok'], r
assert client.demande('/api/connexion', {})['terminal']"
ok=; for _ in $(seq 40); do pgrep -f 'claude auth login' >/dev/null && { ok=1; break; }; sleep .5; done; [ -n "$ok" ]
sleep 4; import -window root "$DIST/../connexion-linux.png"
xdotool search --onlyvisible --class xterm; pkill -f 'claude auth login'   # la fenetre est restee ouverte
FIN
DIST=$D dbus-run-session xvfb-run -a -s '-screen 0 1400x900x24' bash fenetre.sh
sudo apt-get remove -y claudia-assistante
! pgrep -f '^/opt/claudia/python' ; ! pgrep -f '^/usr/bin/python3 -Es /opt/claudia' ; [ ! -e /opt/claudia/app/claudia/coeur.py ]; [ ! -e /usr/bin/claudia ]
# L'archive, dans un dossier avec une espace
mkdir "$T/mon dossier"; tar -xzf "$D/Claudia-Linux-x64.tar.gz" -C "$T/mon dossier"
test "$("$T/mon dossier/claudia/claudia" --version)" = "$V"
"$T/mon dossier/claudia/claudia" demarrer coeur; "$T/mon dossier/claudia/claudia" arreter

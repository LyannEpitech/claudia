"""Demarre et arrete les programmes de Claudia. L'arret ne vise que ceux lances ici."""
import json
import os
import subprocess
import time

from claudia import client, config, systeme
from claudia.config import tr

SERVICES = {'coeur': 'claudia.serveur', 'voix': 'claudia.voix.service', 'bulle': 'claudia.affichage.bulle'}
PIDS = config.chemin('services.json')


def lire():
    try:
        with open(PIDS, encoding='utf8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ecrire(r):
    with open(PIDS + '.tmp', 'w', encoding='utf8') as f:
        json.dump(r, f)
    os.replace(PIDS + '.tmp', PIDS)


def journal(n):
    return config.chemin(n + '.sortie.log')


def tourne(n):
    p = lire().get(n)
    return bool(p) and systeme.vivant(p, SERVICES[n])


def demarrer(noms=None, muet=False):
    "Renvoie les services qui n'ont pas demarre."
    rates = []
    for n in noms or [x for x in SERVICES if x != 'bulle' or config.lis('bulle')]:
        if tourne(n):
            muet or print(f'{n:7}', tr('déjà en marche', 'already running'))
            continue
        with open(journal(n), 'w', encoding='utf8') as f:
            p = systeme.lance_detache(['-m', SERVICES[n]], cwd=config.RACINE, env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'}, stdin=subprocess.DEVNULL, stdout=f, stderr=f)
        ecrire({**lire(), n: p.pid})
        ok = _pret(n, p) if n == 'coeur' or not muet else True
        if not ok:
            rates.append(n)
        muet or print(f'{n:7}', tr('en marche', 'running') if ok else tr(f'ne démarre pas, voir {journal(n)}', f'does not start, see {journal(n)}'))
        if n == 'coeur' and not ok:
            break
    return rates


def _pret(n, p, delai=60):
    fin = time.time() + delai
    while time.time() < fin and p.poll() is None:
        with open(journal(n), encoding='utf8', errors='replace') as f:
            if 'pret' in f.read() and (n != 'coeur' or client.demande('/api/etat', delai=2)):
                return True
        time.sleep(.1)
    return False


def arreter(noms=None, muet=False):
    r = lire()
    for n in noms or ['bulle', 'voix', 'coeur']:
        if n in r:
            if systeme.vivant(r[n], SERVICES[n]):
                systeme.tue(r[n])
                muet or print(f'{n:7}', tr('arrêté', 'stopped'))
            del r[n]
    ecrire(r)


def etat():
    from claudia import taches
    for n in SERVICES:
        print(f'{n:7}', tr('en marche', 'running') if tourne(n) else tr('arrêté', 'stopped'))
    b, L = taches.en_cours()
    b.ferme()
    for x in L:
        print(tr(f"tâche {x['id']} en cours sur {os.path.basename(x['projet'])}", f"task {x['id']} running on {os.path.basename(x['projet'])}"))

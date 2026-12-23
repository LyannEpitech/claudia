"""Pour parler au coeur depuis un autre programme de Claudia."""
import json
import urllib.error
import urllib.request

from claudia import config


def infos():
    try:
        with open(config.chemin('app.json'), encoding='utf8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def demande(chemin, d=None, delai=30):
    "Reponse du coeur, ou None s'il n'est pas lance."
    i = infos()
    if not i:
        return None
    r = urllib.request.Request(f"http://127.0.0.1:{i['port']}{chemin}", None if d is None else json.dumps(d).encode('utf8'), {'Content-Type': 'application/json', 'X-Claudia-Cle': i['cle']})
    try:
        return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=delai))
    except urllib.error.HTTPError as e:
        try:
            return json.load(e)
        except ValueError:
            return None
    except (OSError, ValueError):
        return None


def ecoute(role, delai=20):
    "Evenements du coeur, un par un : (genre, contenu). S'arrete quand la connexion tombe."
    i = infos()
    if not i:
        return
    r = urllib.request.Request(f"http://127.0.0.1:{i['port']}/api/flux?role={role}", headers={'X-Claudia-Cle': i['cle']})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=delai) as f:
            genre = ''
            for l in f:
                l = l.decode('utf8').rstrip('\n')
                if l.startswith('event: '):
                    genre = l[7:]
                elif l.startswith('data: '):
                    yield genre, json.loads(l[6:])
    except (OSError, ValueError):
        return

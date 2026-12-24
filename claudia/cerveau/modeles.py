"""Les modeles Claude ouverts au compte de la personne et leurs niveaux d'effort.

La liste vient de Claude Code lui-meme : un nouveau modele apparait sans changer Claudia. La demander ne consomme rien."""
import json
import re
import subprocess
import threading
import time

from claudia import config
from claudia.cerveau import claude
from claudia.config import EFFORTS
from claudia.projets import plat
from claudia.systeme import SANS_FENETRE

DUREE, DUREE_SECOURS = 1800, 60  # secondes avant de redemander la liste
SECOURS = [{'valeur': v, 'nom': v.capitalize(), 'efforts': list(EFFORTS), 'ancien': False} for v in ('opus', 'fable', 'sonnet', 'haiku')]
_verrou, _garde = threading.Lock(), {}


def demande(exe):
    "Liste donnee par Claude Code, ou ValueError."
    r = subprocess.run([exe, '-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--setting-sources', '', '--strict-mcp-config', '--no-session-persistence'],
                       input='{"type":"control_request","request_id":"modeles","request":{"subtype":"initialize"}}\n', capture_output=True, text=True, encoding='utf8', errors='replace',
                       timeout=20, cwd=config.DONNEES, env=claude.environnement(), creationflags=SANS_FENETRE)
    for ligne in r.stdout.splitlines():
        e = json.loads(ligne)
        if e.get('type') == 'control_response':
            L = [fiche(m) for m in e['response']['response']['models']]
            if L:
                return L
    raise ValueError('pas de liste de modeles')


def fiche(m):
    v, nom = config.valide('modele', m['value']), str(m.get('displayName') or m['value'])
    if v == 'default':  # « Opus 5.5 · Best for... » : le nom du modele est au debut
        nom = str(m.get('description', '')).split(' · ')[0]
    return {'valeur': v, 'nom': nom, 'efforts': [x for x in EFFORTS if x in (m.get('supportedEffortLevels') or ())], 'ancien': v.startswith('claude-')}


def liste():
    exe = claude.programme()
    with _verrou:
        if _garde.get('exe') != exe or time.time() > _garde['fin']:
            try:
                L, d = demande(exe), DUREE
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                L, d = SECOURS, DUREE_SECOURS
            _garde.update(exe=exe, L=L, fin=time.time() + d)
        return _garde['L']


def fiche_de(valeur):
    return next((m for m in liste() if m['valeur'] == valeur), None)


def effort(valeur, voulu):
    "Niveau d'effort a demander : celui voulu, sinon le plus proche en dessous, ou None si ce modele n'en a pas."
    m = fiche_de(valeur)
    L = m['efforts'] if m else EFFORTS
    return next((x for x in reversed(EFFORTS[:EFFORTS.index(voulu) + 1]) if x in L), None)


def trouve(dit):
    "Modele nomme a la voix : « opus » (le plus recent), « opus 4.8 », « fable cinq point deux »."
    x = plat(dit)
    for mot, n in (('un', 1), ('deux', 2), ('trois', 3), ('quatre', 4), ('cinq', 5), ('six', 6), ('sept', 7), ('huit', 8), ('neuf', 9), ('one', 1), ('two', 2), ('three', 3), ('four', 4), ('five', 5), ('seven', 7), ('eight', 8), ('nine', 9)):
        x = re.sub(rf'\b{mot}\b', str(n), x)
    x = re.sub(r' (?:point|virgule) ', ' ', x)
    L = [m for m in liste() if m['valeur'] != 'default']
    return next((m for m in L if x in (m['valeur'], plat(m['nom']))), None)

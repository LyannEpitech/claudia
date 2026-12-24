"""Reglages de Claudia, gardes dans un seul fichier JSON hors du depot. Relus des qu'ils changent, par tous les services."""
import json
import os
import re
import sys
import threading
from pathlib import Path

from claudia import systeme

RACINE = Path(__file__).resolve().parent.parent
DONNEES = Path(os.environ.get('CLAUDIA_DONNEES') or systeme.dossier_donnees()).expanduser().resolve()
FICHIER = DONNEES / 'reglages.json'
PORT = 47910

EFFORTS = ('low', 'medium', 'high', 'xhigh', 'max')
MODELE = re.compile(r'[a-z0-9][\w.:\[\]-]{0,80}')       # la liste vient de Claude Code (cerveau/modeles.py)

# nom : (valeur de depart, controle)
CHOIX = {
    'langue': ('', ('', 'fr', 'en')),                       # vide : celle du systeme
    'permission': ('libre', ('libre', 'demander', 'lecture')),
    'garde': (True, bool),                                  # demande quand meme avant l'irreversible
    'modele': ('sonnet', MODELE),
    'effort': ('low', EFFORTS),
    'modele_taches': ('sonnet', MODELE),
    'effort_taches': ('medium', EFFORTS),
    'eveil': (False, bool),                                 # micro ouvert, reagit au mot « Claudia »
    'micro': ('', str),
    'touche': (0, int),                                     # 0 : touche a gauche du 1
    'voix': (True, bool),                                   # reponses dites a voix haute
    'vitesse': (1.1, (0.6, 1.8)),
    'bulle': (True, bool),
    'regard': (False, bool),                                # garde l'ecran sous les yeux, et les 30 dernieres secondes en memoire
    'whisper': ('small', ('tiny', 'base', 'small', 'medium')),
    'vocabulaire': ('', str),
    'racines': ([], list),                                  # dossiers ou chercher les projets
    'projet': ('', str),
    'editeur': ('', str),
    'mcp': ([], list),                                      # serveurs MCP personnels ouverts a Claudia
    'assistant': (True, bool),                              # propose l'installation de ce qui manque a l'ouverture du dashboard
    'theme': ('auto', ('auto', 'clair', 'sombre')),
}
RACINES = ('Documents', 'Projets', 'projets', 'Projects', 'projects', 'dev', 'code', 'src', 'repos', 'workspace', 'git')
_verrou, _cache = threading.RLock(), {'date': None, 'v': {}}

DONNEES.mkdir(parents=True, exist_ok=True)


def chemin(nom):
    "Chemin d'un fichier de donnees."
    return str(DONNEES / nom)


etat = chemin


def valide(nom, v):
    "Valeur acceptee, ou ValueError."
    if nom not in CHOIX:
        raise ValueError(f'reglage inconnu : {nom}')
    c = CHOIX[nom][1]
    if c is bool:
        if not isinstance(v, bool):
            raise ValueError(nom)
    elif c is str:
        if not isinstance(v, str) or len(v) > 2000:
            raise ValueError(nom)
    elif c is MODELE:
        if not isinstance(v, str) or not c.fullmatch(v):
            raise ValueError(nom)
    elif c is int:
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 1024:
            raise ValueError(nom)
    elif c is list:
        if not isinstance(v, list) or len(v) > 40 or not all(isinstance(x, str) and len(x) < 1000 for x in v):
            raise ValueError(nom)
    elif isinstance(c[0], float):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not c[0] <= v <= c[1]:
            raise ValueError(nom)
    elif v not in c:
        raise ValueError(nom)
    return v


# nom : ce que ca change, pour la documentation et pour Claude
SENS = {
    'langue': ("langue de Claudia. Vide : celle de l'ordinateur.", "Claudia's language. Empty: the computer's."),
    'permission': ("ce qu'elle fait sans demander. libre : tout, sauf l'irréversible. demander : elle demande avant chaque modification et chaque commande. lecture : elle ne modifie rien.", 'what she does without asking. libre: everything except what cannot be undone. demander: she asks before every change and command. lecture: she changes nothing.'),
    'garde': ("demander avant l'irréversible, même en mode libre.", 'ask before anything irreversible, even in free mode.'),
    'modele': ('modèle Claude de la conversation.', 'Claude model for the conversation.'),
    'effort': ("réflexion en conversation. Plus haut : plus lent, et l'abonnement s'use plus vite.", 'thinking level in conversation. Higher: slower, and uses more of the subscription.'),
    'modele_taches': ('modèle Claude des tâches de fond.', 'Claude model for background tasks.'),
    'effort_taches': ('réflexion dans les tâches de fond.', 'thinking level in background tasks.'),
    'eveil': ('micro ouvert, elle réagit au mot « Claudia ».', 'microphone stays open, she reacts to the word "Claudia".'),
    'micro': ("micro utilisé. Vide : celui de l'ordinateur.", "microphone in use. Empty: the computer's."),
    'touche': ('code de la touche « parler », à maintenir. 0 : celle à gauche du 1.', 'code of the "talk" key, to hold. 0: the key left of 1.'),
    'voix': ('dire les réponses à voix haute.', 'say answers out loud.'),
    'vitesse': ('vitesse de la voix.', 'voice speed.'),
    'bulle': ("bulle à l'écran, et dessins par-dessus les fenêtres.", 'on-screen bubble, and drawings over windows.'),
    'regard': ("garder l'écran sous les yeux : réponse plus rapide, et les 30 dernières secondes en mémoire (Linux).", 'keep an eye on the screen: faster answers, and the last 30 seconds in memory (Linux).'),
    'whisper': ("précision de la transcription. Plus gros : plus juste et plus lent. Un autre modèle se télécharge d'abord avec « claudia installer whisper », puis il faut relancer la voix.", 'transcription accuracy. Larger: more accurate and slower. Another model must first be downloaded with "claudia install whisper", then voice restarted.'),
    'vocabulaire': ('noms et mots à mieux reconnaître, séparés par des virgules. Au prochain démarrage de la voix.', 'names and words to recognise better, separated by commas. Applied when voice restarts.'),
    'racines': ('dossiers où chercher les projets. Vide : les dossiers habituels (Documents, Projets, dev, code…).', 'folders to search for projects. Empty: the usual ones (Documents, Projects, dev, code…).'),
    'projet': ('projet actif.', 'active project.'),
    'editeur': ("programme de l'éditeur de code. Vide : le premier trouvé.", 'code editor program. Empty: the first one found.'),
    'mcp': ('serveurs MCP de ton Claude Code ouverts à Claudia.', 'MCP servers from your Claude Code that Claudia may use.'),
    'assistant': ("ouvre l'assistant d'installation au démarrage s'il manque quelque chose", 'opens the setup assistant at start if something is missing'),
    'theme': ('aspect du dashboard.', 'dashboard look.'),
}


def admis(nom):
    "Valeurs possibles, en clair."
    c = CHOIX[nom][1]
    if c is bool:
        return tr('oui, non', 'true, false')
    if c is EFFORTS or isinstance(c, tuple) and isinstance(c[0], str):
        return ', '.join(x or tr('vide', 'empty') for x in c)
    if isinstance(c, tuple):
        return tr(f'de {c[0]} à {c[1]}', f'{c[0]} to {c[1]}')
    return {int: tr('nombre', 'number'), list: tr('liste', 'list')}.get(c, tr('texte', 'text'))


def comprend(nom, v):
    "Valeur donnee par Claude (« oui », « 1.3 », « a, b »), ramenee au bon type et controlee."
    c = CHOIX[nom][1] if nom in CHOIX else None
    if isinstance(v, str):
        x = v.strip()
        if c is bool:
            v = {'true': True, 'oui': True, 'yes': True, 'on': True, '1': True, 'false': False, 'non': False, 'no': False, 'off': False, '0': False}.get(x.lower(), v)
        elif c is int or isinstance(c, tuple) and not isinstance(c[0], str):
            try:
                v = int(x) if c is int else float(x.replace(',', '.'))
            except ValueError:
                pass
        elif c is list:
            v = [y.strip() for y in re.split(r'[,\n]', x) if y.strip()]
        elif c is not None:
            v = x
    elif c is bool and v in (0, 1):
        v = bool(v)
    return valide(nom, v)


def elargit(nom, v):
    "Ce que ce changement laisse faire de plus a Claudia, en quelques mots, ou None. Elle ne se l'accorde jamais seule."
    a = lis(nom)
    if v == a:
        return None
    if nom == 'permission':
        o = ('lecture', 'demander', 'libre')
        return {'libre': tr('passer en mode libre', 'switch to free mode'), 'demander': tr('quitter la lecture seule', 'leave read-only mode')}[v] if o.index(v) > o.index(a) else None
    if nom == 'mcp':
        n = [x for x in v if x not in a]
        return tr('utiliser le serveur MCP ', 'use the MCP server ') + ', '.join(n) if n else None
    if nom == 'editeur':
        return tr(f"utiliser « {v[:80]} » comme éditeur", f'use "{v[:80]}" as the editor') if v else None
    return {('garde', False): tr("ne plus demander avant l'irréversible", 'stop asking before irreversible actions'), ('eveil', True): tr('laisser le micro ouvert', 'keep the microphone open'),
            ('regard', True): tr('garder ton écran sous les yeux', 'keep an eye on your screen')}.get((nom, v)) if isinstance(v, bool) else None


def tout():
    with _verrou:
        try:
            d = os.stat(FICHIER).st_mtime_ns
        except OSError:
            d = 0
        if d != _cache['date']:
            v = {n: c[0] for n, c in CHOIX.items()}
            try:
                for n, x in json.loads(FICHIER.read_text(encoding='utf8')).items():
                    try:
                        v[n] = valide(n, x)
                    except (ValueError, TypeError):
                        pass  # valeur abimee ou d'une autre version : celle de depart
            except (OSError, ValueError, AttributeError):
                pass
            _cache.update(date=d, v=v)
        return dict(_cache['v'])


def lis(nom):
    x = os.environ.get('CLAUDIA_' + nom.upper())
    if x is not None and CHOIX[nom][1] is str:
        return x
    return tout()[nom]


def change(**k):
    "Verifie tout, puis ecrit d'un seul coup."
    for n, v in k.items():
        valide(n, v)
    with _verrou:
        v = {**tout(), **k}
        tmp = str(FICHIER) + '.tmp'
        with open(tmp, 'w', encoding='utf8') as f:
            json.dump(v, f, ensure_ascii=False, indent=1)
        os.replace(tmp, FICHIER)
        _cache['date'] = None
    return v


def langue():
    return os.environ.get('CLAUDIA_LANGUE') or tout()['langue'] or systeme.langue()


def tr(fr, en):
    return en if langue() == 'en' else fr


def racines():
    L = tout()['racines'] or [str(Path.home() / r) for r in RACINES]
    vus, R = set(), []
    for x in L:
        p = Path(x).expanduser()
        if p.is_dir() and (r := p.resolve()) not in vus:
            vus.add(r)
            R.append(r)
    return R


VOIX = {'fr': 'fr_FR-siwis-medium', 'en': 'en_US-ljspeech-medium'}


def fichier_voix():
    return DONNEES / 'modeles' / (VOIX[langue()] + '.onnx')


def touche():
    "Touche « parler » : code virtuel sous Windows, numero X11 sous Linux. Par defaut, celle a gauche du 1."
    t = tout()['touche']
    if t:
        return t
    if not systeme.WINDOWS:
        return 49
    import ctypes
    u = ctypes.windll.user32
    u.GetKeyboardLayout.restype = ctypes.c_void_p
    u.MapVirtualKeyExW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    return u.MapVirtualKeyExW(0x29, 3, u.GetKeyboardLayout(0)) or 0xDE


def erreurs(n=8, jours=2):
    "Dernieres lignes d'erreur des journaux recents, pour le diagnostic. Aucun journal ne contient ce qui est dit."
    import time
    L = []
    for p in ('coeur', 'voix', 'bulle'):
        f = Path(chemin(p + '.log'))
        try:
            if time.time() - f.stat().st_mtime < 86400 * jours:
                L += [f'{x[:8]} {p} {x[9:260]}' for x in f.read_text(encoding='utf8', errors='replace').splitlines()[-400:] if re.search(r'erreur|perdu|panne', x)][-n:]
        except OSError:
            pass
    return L[-2 * n:]


def journal(nom):
    "Fonction d'ecriture datee dans donnees/<nom>.log, remis a zero au-dela de 2 Mo."
    import time
    f = chemin(nom + '.log')

    def log(m):
        try:
            mode = 'w' if os.path.exists(f) and os.path.getsize(f) > 2_000_000 else 'a'
            with open(f, mode, encoding='utf8') as h:
                h.write(f'{time.strftime("%H:%M:%S")} {m}\n')
        except OSError as e:
            print(e, file=sys.stderr)
    return log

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

"""Projets de la personne : ou ils sont, leur etat Git, et les commandes qu'ils connaissent (tests, construction, serveur)."""
import difflib
import json
import os
import re
import subprocess
import threading
import time
import tomllib
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from claudia import config, systeme

SIGNES = ('.git', 'package.json', 'pyproject.toml', 'Cargo.toml', 'go.mod', 'composer.json', 'pom.xml', 'build.gradle', 'CMakeLists.txt', 'Gemfile')
SAUTES = {'node_modules', 'venv', 'dist', 'build', 'target', 'vendor', '__pycache__', 'site-packages', 'snap'}
PROFONDEUR = 3
_verrou, _cache = threading.Lock(), {'t': 0, 'cle': None, 'L': []}


def plat(x):
    x = unicodedata.normalize('NFD', x.lower().replace('œ', 'oe').replace('æ', 'ae'))
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in x if not unicodedata.combining(c))).strip()


def _cherche(d, reste, L):
    try:
        E = list(os.scandir(d))
    except OSError:
        return
    if any(e.name in SIGNES for e in E):
        L.append(Path(d))
        return  # un sous-projet appartient au projet qui le contient
    if reste:
        for e in E:
            if e.is_dir(follow_symlinks=False) and not e.name.startswith('.') and e.name not in SAUTES:
                _cherche(e.path, reste - 1, L)


def _date(p):
    "Derniere activite connue, sans parcourir le projet."
    d = 0
    for x in (p, p / '.git' / 'index', p / '.git' / 'HEAD', p / '.git' / 'logs' / 'HEAD'):
        try:
            d = max(d, x.stat().st_mtime)
        except OSError:
            pass
    return d


def liste(frais=False):
    "Dossiers de projet, du plus recent au plus ancien. Garde 60 secondes."
    R = config.racines()
    cle = tuple(map(str, R))
    with _verrou:
        if frais or _cache['cle'] != cle or time.time() - _cache['t'] > 60:
            L = []
            for r in R:
                _cherche(r, PROFONDEUR, L)
            L = sorted(dict.fromkeys(p.resolve() for p in L), key=_date, reverse=True)
            _cache.update(t=time.time(), cle=cle, L=L)
        return list(_cache['L'])


def trouve(nom):
    "Projet dont le nom ressemble le plus a ce qui a ete entendu, ou None."
    L = liste()
    for p in L:
        if str(p) == nom or p.name == nom:
            return p
    k = plat(nom)
    if not k:
        return None
    N = [(p, plat(p.name)) for p in L]
    colle = k.replace(' ', '')
    for test in (lambda n: n == k, lambda n: n.replace(' ', '') == colle, lambda n: len(colle) >= 4 and n.replace(' ', '').startswith(colle)):
        C = [p for p, n in N if test(n)]
        if C:
            return C[0]
    S = sorted(((difflib.SequenceMatcher(None, colle, n.replace(' ', '')).ratio(), -i, p) for i, (p, n) in enumerate(N)), reverse=True)
    if S and S[0][0] >= .72 and (len(S) < 2 or S[0][0] - S[1][0] >= .04):
        return S[0][2]


def actif():
    p = config.lis('projet')
    return Path(p) if p and Path(p).is_dir() else None


def _git(p, *a):
    r = subprocess.run(['git', '-C', str(p), *a], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=8,
                       env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'LC_ALL': 'C'}, creationflags=systeme.SANS_FENETRE)
    if r.returncode:
        raise OSError(r.stderr.strip()[:200])
    return r.stdout


def git(p):
    "Etat Git, ou None sans depot."
    if not (p / '.git').exists():
        return None
    r = {'branche': '', 'avance': 0, 'retard': 0, 'fichiers': [], 'modifies': 0, 'dernier': None, 'distant': False}
    try:
        for l in _git(p, 'status', '--porcelain=v2', '--branch', '-z').split('\0'):
            if l.startswith('# branch.head '):
                r['branche'] = l[14:]
            elif l.startswith('# branch.ab '):
                a, b = l[12:].split()
                r.update(avance=int(a), retard=-int(b), distant=True)
            elif l[:2] in ('1 ', '2 ', 'u '):
                r['fichiers'].append([l[2:4], l.split(' ', {'1': 8, '2': 9, 'u': 10}[l[0]])[-1]])
            elif l.startswith('? '):
                r['fichiers'].append(['??', l[2:]])
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {**r, 'erreur': str(e)[:200]}
    r['modifies'] = len(r['fichiers'])
    r['fichiers'] = r['fichiers'][:200]
    try:
        h, t, m = _git(p, 'log', '-1', '--format=%h%x00%ct%x00%s').strip().split('\0')
        r['dernier'] = {'hash': h, 't': int(t), 'message': m}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass  # depot sans commit
    return r


def diff(p, fichier=None):
    "Modifications non commitees, limitees en taille."
    a = ['diff', 'HEAD', '--no-color', '--no-ext-diff'] + (['--', fichier] if fichier else [])
    try:
        x = _git(p, *a)
    except OSError:
        x = _git(p, 'diff', '--no-color', '--no-ext-diff')  # aucun commit
    return x[:200_000]


GENRES = {'test': 'tests', 'tests': 'tests', 'build': 'construire', 'dev': 'serveur', 'start': 'serveur', 'serve': 'serveur', 'lint': 'verifier', 'check': 'verifier', 'typecheck': 'verifier', 'format': 'formater'}


def _json(p):
    try:
        x = json.loads(p.read_text(encoding='utf8'))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def _toml(p):
    try:
        return tomllib.loads(p.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def _python(p):
    for v in ('.venv', 'venv'):
        x = p / v / ('Scripts/python.exe' if systeme.WINDOWS else 'bin/python')
        if x.exists():
            return str(x)
    return 'python' if systeme.WINDOWS else 'python3'


def _perso():
    x = _json(Path(config.chemin('commandes.json')))
    return x


def garde_commande(p, nom, commande):
    "Commande choisie par la personne pour ce projet. Vide : l'enleve."
    x = _perso()
    d = x.setdefault(str(p), {})
    if commande:
        d[nom] = commande
    else:
        d.pop(nom, None)
    f = config.chemin('commandes.json')
    with open(f + '.tmp', 'w', encoding='utf8') as h:
        json.dump(x, h, ensure_ascii=False, indent=1)
    os.replace(f + '.tmp', f)


def commandes(p):
    "[{nom, genre, commande}] : liste de mots (sans shell) ou texte choisi par la personne (avec shell)."
    L, vus = [], set()

    def met(nom, c, genre=None, perso=False):
        if nom not in vus:
            vus.add(nom)
            L.append({'nom': nom, 'genre': genre or GENRES.get(nom, ''), 'commande': c, 'perso': perso})

    for n, c in (_perso().get(str(p)) or {}).items():
        met(n, c, GENRES.get(n) or (n if n in GENRES.values() else ''), True)
    pk = _json(p / 'package.json').get('scripts')
    if isinstance(pk, dict):
        outil = next((o for f, o in (('pnpm-lock.yaml', 'pnpm'), ('yarn.lock', 'yarn'), ('bun.lockb', 'bun'), ('bun.lock', 'bun')) if (p / f).exists()), 'npm')
        for n, c in list(pk.items())[:30]:
            if not (n == 'test' and 'no test specified' in str(c)):
                met(n, [outil, 'run', n])
    py = _toml(p / 'pyproject.toml')
    if py or (p / 'tests').is_dir() and any((p / 'tests').glob('*.py')) or (p / 'requirements.txt').exists():
        e = _python(p)
        texte = json.dumps(py)
        if 'pytest' in texte or (p / 'pytest.ini').exists() or (p / 'conftest.py').exists() or (p / 'tests' / 'conftest.py').exists():
            met('tests', [e, '-m', 'pytest', '-q'], 'tests')
        elif (p / 'tests').is_dir() and any((p / 'tests').glob('test_*.py')):
            met('tests', [e, '-m', 'unittest', 'discover', '-s', 'tests', '-t', '.'] if (p / 'tests' / '__init__.py').exists() else [e, '-m', 'unittest', 'discover', '-s', 'tests'], 'tests')
        if 'ruff' in texte:
            met('ruff', [e, '-m', 'ruff', 'check', '.'], 'verifier')
    if (p / 'Cargo.toml').exists():
        for n, g in (('test', 'tests'), ('build', 'construire'), ('run', 'serveur'), ('clippy', 'verifier')):
            met('cargo ' + n, ['cargo', n], g)
    if (p / 'go.mod').exists():
        met('go test', ['go', 'test', './...'], 'tests')
        met('go build', ['go', 'build', './...'], 'construire')
    try:
        for n in re.findall(r'^([a-zA-Z][\w-]*):(?!=)', (p / 'Makefile').read_text(encoding='utf8', errors='replace'), re.M)[:20]:
            met('make ' + n, ['make', n], GENRES.get(n, ''))
    except OSError:
        pass
    return L


def commande(p, nom):
    "Commande par son nom exact, son genre (tests, construire, serveur...) ou un nom proche."
    L = commandes(p)
    k = plat(nom)
    k = {'test': 'tests', 'build': 'construire', 'compile': 'construire', 'dev': 'serveur', 'server': 'serveur', 'lint': 'verifier'}.get(k, k)
    return next((c for c in L if c['nom'] == nom), None) or next((c for c in L if plat(c['nom']) == k), None) or next((c for c in L if c['genre'] == k), None)


def langages(p):
    return [n for f, n in (('package.json', 'JS'), ('tsconfig.json', 'TS'), ('pyproject.toml', 'Python'), ('requirements.txt', 'Python'), ('Cargo.toml', 'Rust'), ('go.mod', 'Go'), ('composer.json', 'PHP'), ('pom.xml', 'Java'), ('Gemfile', 'Ruby'), ('CMakeLists.txt', 'C++')) if (p / f).exists()]


def fiche(p):
    g = git(p)
    if g:
        g = {k: v for k, v in g.items() if k != 'fichiers'}
    return {'chemin': str(p), 'nom': p.name, 'date': _date(p), 'git': g, 'langages': list(dict.fromkeys(langages(p))), 'commandes': commandes(p)}


def fiches(n=60):
    L = liste()[:n]
    with ThreadPoolExecutor(8) as x:
        return list(x.map(fiche, L))


def detail(p):
    return {**fiche(p), 'git': git(p)}


def en_clair(p):
    "Une ou deux phrases, pretes a etre dites."
    tr, g = config.tr, git(p)
    if not g:
        return tr(f"{p.name} n'est pas suivi par Git.", f'{p.name} is not tracked by Git.')
    if g.get('erreur'):
        return tr(f"Git ne répond pas pour {p.name}.", f'Git does not answer for {p.name}.')
    n, L = g['modifies'], []
    L.append(tr('aucune modification', 'no changes') if not n else tr(f"{n} fichier{'s' if n > 1 else ''} modifié{'s' if n > 1 else ''}", f"{n} changed file{'s' if n > 1 else ''}"))
    if g['avance']:
        L.append(tr(f"{g['avance']} commit{'s' if g['avance'] > 1 else ''} à pousser", f"{g['avance']} commit{'s' if g['avance'] > 1 else ''} to push"))
    if g['retard']:
        L.append(tr(f"{g['retard']} à récupérer", f"{g['retard']} to pull"))
    return tr(f"{p.name}, branche {g['branche']} : ", f"{p.name}, branch {g['branche']}: ") + ', '.join(L) + '.'

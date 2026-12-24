"""Ce qu'on ajoute a Claudia : des skills, des plugins et des serveurs MCP.

Chaque extension est copiee dans le dossier de donnees, puis debarrassee de ce qui agirait sans passer par claudia.cerveau.droits :
scripts automatiques (hooks), autorisations accordees d'avance, programmes places devant ceux du systeme. L'original n'est jamais modifie.
Les cles et valeurs privees restent dans extensions.json, lisible par la personne seule, et ne sont jamais renvoyees a la page."""
import hashlib
import json
import os
import re
import shlex
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

from claudia import config, systeme
from claudia.config import tr
from claudia.projets import plat

FICHIER = config.DONNEES / 'extensions.json'
DOSSIER = config.DONNEES / 'extensions'
SKILLS, PAUSE, PLUGINS = DOSSIER / 'perso' / 'skills', DOSSIER / 'pause', DOSSIER / 'plugins'
API, BRUT = 'https://api.github.com', 'https://raw.githubusercontent.com'
FICHIERS_MAX, OCTETS_MAX, VUS_MAX = 2000, 60_000_000, 30_000
SAUTES = {'.git', 'node_modules', '__pycache__', '.venv', '.DS_Store'}
NOM = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}')
# Dans l'en-tete d'une skill, d'une commande ou d'un agent : ce qui accorde des droits, lance un script, ou change le modele choisi par la personne
ECARTES = {'allowedtools', 'hooks', 'permissionmode', 'mcpservers', 'shell', 'model', 'effort', 'disablemodelinvocation'}
VARIABLE = re.compile(r'\$\{(?:user_config\.)?(\w+)(?::-([^}]*))?\}')
_verrou, _examens = threading.RLock(), {}


# --- la liste
def lis():
    v = {'skills': {}, 'plugins': {}, 'serveurs': {}, 'valeurs': {}}
    try:
        x = json.loads(FICHIER.read_text(encoding='utf8'))
        v.update({k: x[k] for k in v if isinstance(x.get(k), dict)})
    except (OSError, ValueError, AttributeError):
        pass
    return v


def _garde(v):
    utiles = {n for s in _serveurs_bruts(v).values() for n in _variables(s['config'])}
    v['valeurs'] = {k: x for k, x in v['valeurs'].items() if k in utiles}  # une cle ne survit pas a son serveur
    tmp = str(FICHIER) + '.tmp'
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf8') as f:
        json.dump(v, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER)


def empreinte():
    "Change des que Claude doit etre rouvert pour voir une extension."
    try:
        return hashlib.sha1(FICHIER.read_bytes()).hexdigest()
    except OSError:
        return ''


def _nom(x):
    n = re.sub(r'[^a-z0-9_-]+', '-', plat(str(x)).replace(' ', '-')).strip('-_')[:64]
    if not NOM.fullmatch(n):
        raise ValueError(tr('Il faut un nom avec des lettres ou des chiffres.', 'A name with letters or digits is needed.'))
    return n


# --- nettoyage
def entete(texte):
    "(lignes de l'en-tete par cle, corps). Un en-tete commence et finit par une ligne « --- »."
    L = texte.lstrip('\ufeff \t\r\n').splitlines()
    if not L or L[0].strip() != '---':
        return {}, texte
    fin = next((i for i in range(1, len(L)) if L[i].strip() == '---'), None)
    if fin is None:
        return {}, '\n' + '\n'.join(L[1:])
    R, cle = {}, None
    for l in L[1:fin]:
        m = re.match(r'([A-Za-z_][\w-]*)\s*:(?=\s|$)', l)
        if m:
            cle = m[1] if m[1] not in R else None
            if cle:
                R[cle] = [l]
        elif cle and (not l.strip() or l[0] in ' \t' or l.startswith('- ')):
            R[cle].append(l)
        else:
            cle = None  # cle entre guillemets, forme compacte… : rien d'ambigu ne passe
    return R, '\n'.join(L[fin + 1:])


def valeur(lignes):
    "Valeur simple d'une cle d'en-tete, en une ligne."
    x = [lignes[0].split(':', 1)[1].strip()] + [l.strip() for l in lignes[1:]]
    if re.fullmatch(r'[>|][+-]?\d?', x[0]):
        x = x[1:]
    x = ' '.join(y for y in x if y)
    if len(x) > 1 and x[0] == x[-1] == '"':
        try:
            return str(json.loads(x))
        except ValueError:
            return x[1:-1]
    return x[1:-1].replace("''", "'") if len(x) > 1 and x[0] == x[-1] == "'" else x


def nettoie_texte(texte):
    "(texte sans autorisation d'avance ni script automatique, cles enlevees)"
    E, corps = entete(texte)
    otees = [k for k in E if re.sub('[-_]', '', k).lower() in ECARTES]
    if not E:
        return corps, []
    return '\n'.join(['---', *(l for k, L in E.items() if k not in otees for l in L), '---', corps]), otees


def _nettoie_md(dossier):
    otees = set()
    for f in dossier.rglob('*'):
        if f.is_file() and f.suffix.lower() in ('.md', '.markdown', '.mdx'):
            t = f.read_text(encoding='utf8', errors='replace')
            if t.lstrip('\ufeff \t\r\n').startswith('---'):
                neuf, o = nettoie_texte(t)
                otees.update(o)
                f.write_text(neuf, encoding='utf8')
    return otees


def _json(f):
    try:
        x = json.loads(Path(f).read_text(encoding='utf-8-sig'))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def _nettoie_plugin(d, nom):
    "Reecrit le manifeste avec le strict necessaire. Renvoie la fiche : description, serveurs, ce qui a ete enleve."
    M = _json(d / '.claude-plugin' / 'plugin.json')
    enleve = {tr('autorisations accordées d\'avance', 'permissions granted in advance')} if 'allowed-tools' in _nettoie_md(d) else set()
    S = {}
    for x in [_json(d / '.mcp.json')] + [_json(d / y) if isinstance(y, str) and _sur(y) else y for y in (M.get('mcpServers') if isinstance(M.get('mcpServers'), list) else [M.get('mcpServers')])]:
        if isinstance(x, dict):
            for n, c in (x.get('mcpServers') if isinstance(x.get('mcpServers'), dict) else x).items():
                try:
                    S[_nom(n)] = serveur(c)
                except (ValueError, TypeError, AttributeError):
                    enleve.add(tr(f'serveur {n} (forme non prise en charge)', f'server {n} (unsupported form)'))
    if M.get('hooks') or (d / 'hooks' / 'hooks.json').exists():
        enleve.add(tr('scripts automatiques', 'automatic scripts'))
    for n, quoi in (('bin', tr('programmes ajoutés au système', 'programs added to the system')), ('monitors', tr('surveillances', 'monitors')), ('output-styles', None), ('themes', None), ('workflows', None)):
        if (d / n).exists():
            shutil.rmtree(d / n) if (d / n).is_dir() else (d / n).unlink()
            enleve |= {quoi} if quoi else set()
    for n in ('.mcp.json', '.lsp.json', 'settings.json', 'hooks/hooks.json'):
        (d / n).unlink(missing_ok=True)
    shutil.rmtree(d / '.claude-plugin', True)
    (d / '.claude-plugin').mkdir()
    chemins = {k: L for k in ('skills', 'commands', 'agents') if (L := [y for y in (M[k] if isinstance(M.get(k), list) else [M.get(k)]) if isinstance(y, str) and _sur(y)])}
    desc = str(M.get('description') or '')[:600]
    (d / '.claude-plugin' / 'plugin.json').write_text(json.dumps({'name': nom, 'version': str(M.get('version') or '1.0.0'), 'description': desc, **chemins}, ensure_ascii=False), encoding='utf8')
    defauts = {k: str(x['default']) for k, x in (M.get('userConfig') or {}).items() if isinstance(x, dict) and x.get('default') is not None} if isinstance(M.get('userConfig'), dict) else {}
    contenu = [p.parent.name for p in sorted(d.rglob('SKILL.md'))] + [p.stem for p in sorted((d / 'commands').rglob('*.md'))]
    return {'desc': desc, 'serveurs': S, 'defauts': defauts, 'enleve': sorted(enleve), 'contenu': contenu[:60], 'agents': len(list((d / 'agents').glob('*.md')))}


def _sur(chemin):
    return chemin.startswith('./') and '..' not in Path(chemin).parts and '\\' not in chemin


# --- d'ou vient une extension
class Local:
    "Un dossier de ce PC."
    telecharge = False

    def __init__(self, d, nom=None):
        self.d, self.nom, self.F = Path(d), nom or Path(d).name, {}
        n = 0
        for base, D, L in os.walk(self.d):
            D[:] = [x for x in D if x not in SAUTES and not os.path.islink(os.path.join(base, x))]
            n += len(L) + len(D)
            if n > VUS_MAX:
                raise ValueError(tr('Ce dossier est trop grand : donne celui de la skill ou du plugin.', 'This folder is too large: give the one of the skill or plugin.'))
            for x in L:
                p = Path(base) / x
                if x not in SAUTES and p.is_file() and not p.is_symlink():
                    self.F[p.relative_to(self.d).as_posix()] = p.stat().st_size

    def lit(self, f):
        return (self.d / f).read_bytes()


class Zip:
    "Une archive .zip ou .skill de ce PC."
    telecharge = False

    def __init__(self, f):
        self.z, self.nom = zipfile.ZipFile(f), Path(f).stem
        self.F = {i.filename: i.file_size for i in self.z.infolist() if not i.is_dir() and i.external_attr >> 28 != 10}

    def lit(self, f):
        return self.z.read(f)


class GitHub:
    "Un depot public. La liste des fichiers et leur taille arrivent d'abord ; rien d'autre n'est telecharge sans accord."
    telecharge = True

    def __init__(self, depot, ref='', sous='', sha=''):
        self.depot, self.sous = depot, sous.strip('/')
        self.nom = self.sous.rsplit('/', 1)[-1] or depot.rsplit('/', 1)[-1]
        self.ref = sha or self._va(f'{API}/repos/{depot}/commits/{quote(ref or "HEAD", safe="")}', 'application/vnd.github.sha').decode()
        if not re.fullmatch(r'[0-9a-f]{40}', self.ref):
            raise ValueError(tr('Réponse inattendue de GitHub.', 'Unexpected answer from GitHub.'))
        a = json.loads(self._va(f'{API}/repos/{depot}/git/trees/{self.ref}?recursive=1'))
        p = self.sous + '/' if self.sous else ''
        T = {x['path'][len(p):]: x for x in a['tree'] if x['type'] == 'blob' and x['mode'] != '120000' and x['path'].startswith(p) and not SAUTES & set(x['path'].split('/'))}
        if a.get('truncated') and not T:
            raise ValueError(tr('Ce dépôt est trop grand : donne le lien du sous-dossier.', 'This repository is too large: link to the subfolder.'))
        self.F, self.sha = {f: x['size'] for f, x in T.items()}, {f: x['sha'] for f, x in T.items()}

    @staticmethod
    def _va(url, accepte='application/vnd.github+json'):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': accepte}), timeout=30) as r:
                return r.read(OCTETS_MAX)
        except urllib.error.HTTPError as x:
            raise ValueError({404: tr('Introuvable sur GitHub, ou dépôt privé.', 'Not found on GitHub, or private repository.'), 422: tr('Introuvable sur GitHub.', 'Not found on GitHub.'),
                              403: tr("GitHub limite les demandes : réessaie dans une heure.", 'GitHub is limiting requests: try again in an hour.'), 429: tr("GitHub limite les demandes : réessaie dans une heure.", 'GitHub is limiting requests: try again in an hour.')}.get(x.code) or f'GitHub : {x.code}') from None
        except OSError:
            raise ValueError(tr('GitHub ne répond pas.', 'GitHub is not answering.')) from None

    def lit(self, f):
        x = self._va(f"{BRUT}/{self.depot}/{self.ref}/{quote((self.sous + '/' if self.sous else '') + f)}", '*/*')
        if hashlib.sha1(b'blob %d\0' % len(x) + x).hexdigest() != self.sha[f]:
            raise ValueError(tr(f'Fichier abîmé pendant le téléchargement : {f}', f'File damaged during download: {f}'))
        return x


def _source(x):
    "Lien GitHub, « proprietaire/depot », dossier, archive, ou « nom@catalogue »."
    x = str(x).strip().strip('"\'')
    if not x or len(x) > 1000:
        raise ValueError(tr('Donne un lien GitHub, un dossier ou un nom du catalogue.', 'Give a GitHub link, a folder or a catalogue name.'))
    m = re.fullmatch(r'(?:https?://)?(?:www\.)?github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?(?:/(?:tree|blob)/([^/?#]+)(?:/([^?#]*))?)?/?(?:[?#].*)?', x)
    if m:
        s = re.sub(r'(?:^|/)SKILL\.md$', '', m[3] or '')
        return GitHub(m[1], m[2] or '', s), False
    if re.match(r'https?://', x):
        raise ValueError(tr('Seuls les liens GitHub sont pris en charge ici. Pour un serveur MCP, utilise la partie « Serveur MCP ».', 'Only GitHub links are supported here. For an MCP server, use the "MCP server" part.'))
    p = Path(x).expanduser()
    if p.is_absolute() and p.exists():
        if p.is_dir():
            return Local(p.resolve()), False
        if p.name == 'SKILL.md':
            return Local(p.resolve().parent), False
        if zipfile.is_zipfile(p):
            return Zip(p), False
        raise ValueError(tr("Ce fichier n'est ni une skill ni une archive.", 'This file is neither a skill nor an archive.'))
    e = next((e for e in catalogue_brut() if x in (e['cle'], e['nom'])), None)
    if e:
        return _du_catalogue(e), True
    if re.fullmatch(r'[\w.-]+/[\w.-]+', x):
        return GitHub(x), False
    raise ValueError(tr(f'Je ne trouve pas « {x} ».', f'I cannot find "{x}".'))


# --- catalogue : les places de marche deja connues de Claude Code sur ce PC
def _claude():
    return Path.home() / '.claude'


def catalogue_brut():
    R = []
    for f in sorted(_claude().glob('plugins/marketplaces/*/.claude-plugin/marketplace.json')):
        m = _json(f)
        for p in m.get('plugins') or []:
            s = p.get('source') if isinstance(p, dict) else None
            if isinstance(s, str) and _sur(s) or isinstance(s, dict) and _depot(s):
                R.append({'cle': f"{p.get('name')}@{m.get('name')}", 'nom': str(p.get('name')), 'titre': str(p.get('displayName') or p.get('name')), 'desc': str(p.get('description') or ''), 'genre': str(p.get('category') or ''), 'source': s, 'racine': f.parent.parent})
    return R


def _depot(s):
    m = re.fullmatch(r'(?:https://github\.com/)?([\w.-]+/[\w.-]+?)(?:\.git)?/?', str(s.get('repo') or s.get('url') or ''))
    return m[1] if m and s.get('source') in ('github', 'url', 'git-subdir') else None


def _du_catalogue(e):
    s = e['source']
    if isinstance(s, str):
        return Local((e['racine'] / s).resolve(), e['nom'])
    sha = str(s.get('sha') or '')
    g = GitHub(_depot(s), str(s.get('ref') or ''), str(s.get('path') or ''), sha if re.fullmatch(r'[0-9a-f]{40}', sha) else '')
    g.nom = e['nom']
    return g


def catalogue(mots=''):
    M = plat(mots).split()
    P = set(lis()['plugins'])
    L = [{k: e[k] for k in ('cle', 'nom', 'titre', 'genre')} | {'desc': e['desc'][:400], 'deja': e['nom'] in P} for e in catalogue_brut() if all(m in plat(f"{e['nom']} {e['titre']} {e['desc']} {e['genre']}") for m in M)]
    L.sort(key=lambda e: (not all(m in plat(e['nom'] + ' ' + e['titre']) for m in M), e['titre'].lower()))
    return L


def chez_claude():
    "Skills et plugins que la personne a deja dans Claude Code, et que Claudia n'a pas."
    v, L, base = lis(), [], _claude() / 'skills'
    for f in sorted([*base.glob('*/SKILL.md'), *base.glob('*/*/SKILL.md'), *base.glob('*/*/*/SKILL.md'), *base.glob('*/*/*/*/SKILL.md')]):
        E, _ = entete(f.read_text(encoding='utf8', errors='replace'))
        n = f.parent.name
        if NOM.fullmatch(n) and n not in v['skills']:
            L.append({'genre': 'skill', 'nom': n, 'desc': valeur(E['description'])[:300] if 'description' in E else '', 'source': str(f.parent)})
    for cle, I in (_json(_claude() / 'plugins' / 'installed_plugins.json').get('plugins') or {}).items():
        d = I[0].get('installPath') if isinstance(I, list) and I and isinstance(I[0], dict) else None
        n = cle.split('@')[0]
        if d and Path(d).is_dir() and n not in v['plugins']:
            L.append({'genre': 'plugin', 'nom': n, 'desc': str(_json(Path(d) / '.claude-plugin' / 'plugin.json').get('description') or '')[:300], 'source': d})
    return L


# --- ajouter
def examine(source):
    "Ce que contient une source et ce que pese chaque element, avant tout telechargement et tout ajout."
    s, plugin = _source(source)
    P = [f[:-len('.claude-plugin/plugin.json')] for f in s.F if f.endswith('.claude-plugin/plugin.json')]
    if plugin or not P and any(f.startswith(('commands/', 'agents/')) for f in s.F) and any(re.fullmatch(r'skills/[^/]+/SKILL\.md|commands/.*\.md', f) for f in s.F):
        P = ['']
    S = [f[:-len('SKILL.md')] for f in s.F if f == 'SKILL.md' or f.endswith('/SKILL.md')]
    hors = lambda d, L: not any(d != x and d.startswith(x) for x in L)
    P = [d for d in P if hors(d, P)]
    S = [d for d in S if hors(d, S) and not any(d.startswith(x) for x in P)]
    v, E = lis(), []
    for genre, D in (('plugin', P), ('skill', S)):
        for d in sorted(D):
            F = {f: n for f, n in s.F.items() if f.startswith(d)}
            try:
                m = json.loads(s.lit(d + '.claude-plugin/plugin.json')) if genre == 'plugin' and not s.telecharge and d + '.claude-plugin/plugin.json' in s.F else {}
                n = _nom(str(m.get('name') or '') or d.rstrip('/').rsplit('/', 1)[-1] or s.nom)
            except (ValueError, AttributeError):
                continue
            E.append({'chemin': d, 'genre': genre, 'nom': n, 'fichiers': len(F), 'taille': sum(F.values()), 'deja': n in v[genre + 's']})
    if not E:
        raise ValueError(tr('Aucune skill ni aucun plugin ici : il faut un fichier SKILL.md ou .claude-plugin/plugin.json.', 'No skill or plugin here: a SKILL.md or .claude-plugin/plugin.json file is needed.'))
    with _verrou:
        for k in [k for k, x in _examens.items() if time.time() - x['t'] > 1800]:
            del _examens[k]
        _examens[str(source).strip()] = {'t': time.time(), 's': s, 'E': {e['chemin']: e for e in E}}
    return {'source': str(source).strip(), 'telecharge': s.telecharge, 'elements': E[:300]}


def _choisis(source, chemins):
    x = _examens.get(str(source).strip())
    if not x:
        raise ValueError(tr("Il faut d'abord examiner cette source.", 'This source must be examined first.'))
    if not chemins and len(x['E']) == 1:
        chemins = list(x['E'])
    L = [e for c, e in x['E'].items() if c in (chemins or ()) or e['nom'] in (chemins or ())]
    if not L:
        raise ValueError(tr('Choisis ce que tu veux ajouter : ', 'Choose what to add: ') + ', '.join(e['nom'] for e in list(x['E'].values())[:40]))
    return x['s'], L


def taille(n):
    return f'{n / 1e6:.1f} Mo'.replace('.', ',') if n >= 1e6 else f'{max(1, round(n / 1000))} Ko'


def ajoute(source, chemins=()):
    "Copie, ou telecharge, les elements choisis d'une source deja examinee. Renvoie leurs noms."
    s, L = _choisis(source, chemins)
    if sum(e['fichiers'] for e in L) > FICHIERS_MAX or sum(e['taille'] for e in L) > OCTETS_MAX:
        raise ValueError(tr('Trop gros : 60 Mo et 2000 fichiers au plus à la fois.', 'Too large: at most 60 MB and 2000 files at a time.'))
    for e in L:
        tmp = DOSSIER / 'arrive' / f"{e['nom']}-{time.time_ns()}"
        try:
            F = [f for f in s.F if f.startswith(e['chemin'])]

            def copie(f):
                p = tmp / f[len(e['chemin']):]
                if not p.resolve().is_relative_to(tmp.resolve()):
                    raise ValueError(tr("Chemin interdit dans l'archive.", 'Forbidden path in the archive.'))
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(s.lit(f))
            tmp.mkdir(parents=True)
            with ThreadPoolExecutor(8 if s.telecharge else 1) as x:
                list(x.map(copie, F))
            _installe(e['genre'], e['nom'], tmp, str(source).strip(), e['chemin'])
        finally:
            shutil.rmtree(tmp, True)
    return [e['nom'] for e in L]


def _pose(tmp, but):
    but.parent.mkdir(parents=True, exist_ok=True)
    if but.exists():
        shutil.rmtree(but)
    shutil.move(str(tmp), str(but))


def _installe(genre, nom, tmp, source='', chemin=''):
    with _verrou:
        v = lis()
        actif = v[genre + 's'].get(nom, {}).get('actif', True)
        if genre == 'skill':
            otees = _nettoie_md(tmp)
            E, _ = entete((tmp / 'SKILL.md').read_text(encoding='utf8'))
            x = {'desc': valeur(E['description'])[:600] if 'description' in E else '', 'enleve': [tr("autorisations accordées d'avance", 'permissions granted in advance')] if 'allowed-tools' in otees else []}
            _pose(tmp, (SKILLS if actif else PAUSE) / nom)
        else:
            x = _nettoie_plugin(tmp, nom)
            _pose(tmp, PLUGINS / nom)
        v[genre + 's'][nom] = {**x, 'actif': actif, 'source': source, 'chemin': chemin, 't': time.time()}
        _garde(v)


def ecrit(nom, description='', contenu='', texte=None):
    "Cree ou remplace une skill ecrite ici : description et consignes, ou le fichier SKILL.md entier."
    n = _nom(nom)
    if texte is None:
        if not description.strip() or not contenu.strip():
            raise ValueError(tr('Il faut dire quand utiliser la skill, et ce que Claudia doit faire.', 'Say when to use the skill, and what Claudia must do.'))
        texte = f"---\nname: {n}\ndescription: {json.dumps(' '.join(description.split())[:1000], ensure_ascii=False)}\n---\n\n{contenu.strip()}\n"
    if not texte.strip() or len(texte) > 200_000:
        raise ValueError(tr('Texte vide ou trop long.', 'Empty or too long text.'))
    with _verrou:
        ancien = lis()['skills'].get(n)
        tmp = DOSSIER / 'arrive' / f'{n}-{time.time_ns()}'
        try:
            if ancien:  # ses autres fichiers restent
                shutil.copytree(_dossier_skill(n), tmp)
            else:
                tmp.mkdir(parents=True)
            (tmp / 'SKILL.md').write_text(texte, encoding='utf8')
            _installe('skill', n, tmp, (ancien or {}).get('source', ''), (ancien or {}).get('chemin', ''))
        finally:
            shutil.rmtree(tmp, True)
    return n


def _dossier_skill(n):
    return SKILLS / n if (SKILLS / n).exists() else PAUSE / n


def texte(nom):
    if nom not in lis()['skills']:
        raise ValueError(tr('Skill inconnue.', 'Unknown skill.'))
    with _verrou:  # pas pendant un remplacement
        return (_dossier_skill(nom) / 'SKILL.md').read_text(encoding='utf8')


# --- serveurs MCP
def _textes(d):
    return {str(k): str(x) for k, x in d.items()} if isinstance(d, dict) else {}


def serveur(c):
    "Configuration verifiee : seulement ce qui sert a joindre le serveur."
    if not isinstance(c, dict):
        raise ValueError('serveur')
    if c.get('command'):
        if not isinstance(c['command'], str) or not isinstance(c.get('args') or [], list):
            raise ValueError('serveur')
        return {'type': 'stdio', 'command': c['command'], 'args': [str(a) for a in c.get('args') or []], 'env': _textes(c.get('env'))}
    url = str(c.get('url') or c.get('serverUrl') or '')
    u = urlsplit(url)
    if u.scheme not in ('https', 'wss') and not (u.scheme in ('http', 'ws') and u.hostname in ('localhost', '127.0.0.1', '::1')) or not u.hostname:
        raise ValueError(tr('Il faut une adresse https, ou une commande.', 'An https address or a command is needed.'))
    t = {'sse': 'sse', 'ws': 'ws'}.get(str(c.get('type') or c.get('transport') or ''), 'sse' if u.path.rstrip('/').endswith('/sse') else 'http')
    return {'type': t, 'url': url, 'headers': _textes(c.get('headers'))}


def lis_serveurs(x, nom=''):
    "Comprend ce que donnent les documentations : adresse, commande, bloc JSON, ou « claude mcp add … ». Renvoie {nom: configuration}."
    x = x.strip()
    if x.startswith('{') or re.match(r'"[\w-]+"\s*:', x):
        try:
            d = json.loads(x if x.startswith('{') else '{' + x.rstrip(',') + '}')
        except ValueError:
            raise ValueError(tr("Ce bloc JSON est mal formé.", 'This JSON block is malformed.')) from None
        d = next((d[k] for k in ('mcpServers', 'servers') if isinstance(d.get(k), dict)), d)
        if 'command' in d or 'url' in d or 'serverUrl' in d:
            d = {nom: d}
        return {_nom(n): serveur(c) for n, c in d.items()}
    try:
        L = shlex.split(x, posix=not systeme.WINDOWS)
    except ValueError:
        raise ValueError(tr('Commande mal formée.', 'Malformed command.')) from None
    if systeme.WINDOWS:
        L = [a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in '"\'' else a for a in L]
    if not L:
        raise ValueError(tr('Donne une adresse ou une commande.', 'Give an address or a command.'))
    if L[:3] == ['claude', 'mcp', 'add-json']:
        R = [a for a in L[3:] if not a.startswith('-') and a not in ('user', 'local', 'project')]
        return lis_serveurs(R[1], R[0]) if len(R) > 1 else lis_serveurs('')
    if L[:3] == ['claude', 'mcp', 'add']:
        L, genre, env, tetes, R = L[3:], '', {}, {}, []
        while L:
            a = L.pop(0)
            if a == '--':
                R += L
                break
            if a in ('-t', '--transport', '-s', '--scope') and L:
                genre = L.pop(0) if a in ('-t', '--transport') else (L.pop(0), genre)[1]
            elif a in ('-e', '--env'):
                while L and re.match(r'\w+=', L[0]):
                    k, _, val = L.pop(0).partition('=')
                    env[k] = val
            elif a in ('-H', '--header'):
                while L and re.match(r'[\w-]+:', L[0]) and '://' not in L[0].split(' ')[0]:
                    k, _, val = L.pop(0).partition(':')
                    tetes[k] = val.strip()
            else:
                R.append(a)
        if len(R) < 2:
            raise ValueError(tr('Commande incomplète.', 'Incomplete command.'))
        c = {'url': R[1], 'type': genre, 'headers': tetes} if re.match(r'https?://', R[1]) else {'command': R[1], 'args': R[2:], 'env': env}
        return {_nom(nom or R[0]): serveur(c)}
    if re.match(r'\w+://', L[0]):
        h = urlsplit(L[0]).hostname or ''
        return {_nom(nom or next((p for p in h.split('.') if p not in ('mcp', 'www', 'api')), h)): serveur({'url': L[0]})}
    env = {}
    while L and re.match(r'[A-Za-z_]\w*=', L[0]):
        k, _, val = L.pop(0).partition('=')
        env[k] = val
    if not L:
        raise ValueError(tr('Commande incomplète.', 'Incomplete command.'))
    paquet = next((a for a in L[1:] if not a.startswith('-')), L[0])
    return {_nom(nom or re.sub(r'@[\w.^~-]*$', '', paquet).rsplit('/', 1)[-1]): serveur({'command': L[0], 'args': L[1:], 'env': env})}


def ajoute_serveurs(x, nom='', prives=''):
    "prives : lignes « NOM=valeur » (programme) ou « Nom: valeur » (en-tete d'une adresse)."
    S = lis_serveurs(x, nom)
    if not S:
        raise ValueError(tr('Aucun serveur trouvé.', 'No server found.'))
    for l in str(prives or '').splitlines():
        if l.strip():
            m = re.fullmatch(r'\s*([\w-]+)\s*[=:]\s*(.*?)\s*', l)
            if not m:
                raise ValueError(tr('Une valeur par ligne : NOM=valeur.', 'One value per line: NAME=value.'))
            for c in S.values():
                c['env' if c['type'] == 'stdio' else 'headers'][m[1]] = m[2]
    with _verrou:
        v = lis()
        if 'claudia' in S:
            raise ValueError(tr('Ce nom est réservé.', 'This name is reserved.'))
        for n, c in S.items():
            v['serveurs'][n] = {'config': c, 'actif': True, 't': time.time()}
        _garde(v)
    return list(S)


def _variables(c):
    "{nom: valeur par defaut ou None} attendues par une configuration."
    return {m[1]: m[2] for x in [c.get('command', ''), c.get('url', ''), *c.get('args', ()), *(c.get('env') or {}).values(), *(c.get('headers') or {}).values()] for m in VARIABLE.finditer(x) if not m[1].startswith('CLAUDE_PLUGIN')}


def _serveurs_bruts(v):
    "Tous les serveurs ajoutes, ceux des plugins compris : {nom: {config, actif, plugin, defauts}}"
    R = {n: {**x, 'plugin': '', 'defauts': {}} for n, x in v['serveurs'].items()}
    for p, x in v['plugins'].items():
        for n, c in (x.get('serveurs') or {}).items():
            R[n if n not in R and n != 'claudia' else f'{p}-{n}'] = {'config': c, 'actif': x['actif'], 'plugin': p, 'defauts': x.get('defauts') or {}}
    return R


def _remplit(s, V):
    "(configuration prete, valeurs qui manquent)"
    manque = set()

    def r(x):
        def une(m):
            if m[1] in ('CLAUDE_PLUGIN_ROOT', 'CLAUDE_PLUGIN_DATA'):
                d = PLUGINS / s['plugin'] if m[1].endswith('ROOT') else DOSSIER / 'donnees' / (s['plugin'] or 'x')
                d.mkdir(parents=True, exist_ok=True)
                return str(d)
            y = V.get(m[1]) or s['defauts'].get(m[1]) or (os.environ.get(m[1]) if not m[1].upper().startswith(('ANTHROPIC', 'CLAUDE')) else None) or m[2]
            if y is None:
                manque.add(m[1])
            return y or ''
        return VARIABLE.sub(une, x)
    c = s['config']
    return {k: r(x) if isinstance(x, str) else [r(y) for y in x] if isinstance(x, list) else {a: r(b) for a, b in x.items()} for k, x in c.items()}, sorted(manque)


def valeurs(d):
    "Garde des valeurs privees demandees par des serveurs. Une valeur vide efface."
    with _verrou:
        v = lis()
        for k, x in d.items():
            if not re.fullmatch(r'\w{1,80}', k) or not isinstance(x, str) or len(x) > 5000:
                raise ValueError('valeur')
            v['valeurs'][k] = x.strip()
        v['valeurs'] = {k: x for k, x in v['valeurs'].items() if x}
        _garde(v)


# --- activer, enlever
def trouve(nom, genre=''):
    "(genre, nom) de l'extension la plus proche de ce qui est dit, ou None."
    import difflib
    v, k = lis(), plat(nom).replace(' ', '')
    L = [(g, n) for g in ('skill', 'plugin', 'serveur') if not genre or g == genre for n in v[g + 's']]
    S = sorted(((1.0 if n == nom or plat(n).replace(' ', '') == k else difflib.SequenceMatcher(None, k, plat(n).replace(' ', '')).ratio(), g, n) for g, n in L), reverse=True)
    return (S[0][1], S[0][2]) if S and S[0][0] >= .75 else None


def _verifie(genre, nom, v):
    if genre not in ('skill', 'plugin', 'serveur') or nom not in v[genre + 's']:
        raise ValueError(tr('Extension inconnue.', 'Unknown extension.'))


def active(genre, nom, actif):
    with _verrou:
        v = lis()
        _verifie(genre, nom, v)
        if genre == 'skill':
            de, a = (PAUSE, SKILLS) if actif else (SKILLS, PAUSE)
            if (de / nom).exists():
                _pose(de / nom, a / nom)
        v[genre + 's'][nom]['actif'] = bool(actif)
        _garde(v)


def enleve(genre, nom):
    with _verrou:
        v = lis()
        _verifie(genre, nom, v)
        for d in {'skill': (SKILLS / nom, PAUSE / nom), 'plugin': (PLUGINS / nom, DOSSIER / 'donnees' / nom)}.get(genre, ()):
            shutil.rmtree(d, True)
        del v[genre + 's'][nom]
        _garde(v)


# --- pour Claude Code, et pour la page
def pour_claude():
    "(dossiers a charger, serveurs prets a lancer)"
    with _verrou:
        v = lis()
        D = [str(PLUGINS / n) for n, x in v['plugins'].items() if x['actif'] and (PLUGINS / n).is_dir()]
        if any(x['actif'] for x in v['skills'].values()):
            m = SKILLS.parent / '.claude-plugin'
            m.mkdir(parents=True, exist_ok=True)
            (m / 'plugin.json').write_text('{"name": "perso", "version": "1.0.0", "description": "Skills ajoutees par la personne"}', encoding='utf8')
            D.insert(0, str(SKILLS.parent))
        S = {}
        for n, s in _serveurs_bruts(v).items():
            c, manque = _remplit(s, v['valeurs'])
            if s['actif'] and not manque:
                S[n] = c
        return D, S


def _montre(c):
    "Une configuration sans rien de prive."
    if c['type'] != 'stdio':
        u = urlsplit(c['url'])
        return f'{u.scheme}://{u.hostname}{f":{u.port}" if u.port else ""}{u.path}'
    R, cache = [c['command']], False
    for a in c['args']:
        long = re.fullmatch(r'[\w.~+/=-]{24,}', a) and re.search(r'\d', a) and re.search(r'[A-Za-z]', a) and not a.startswith(('/', '.', '@', '-')) and '/' not in a
        if cache or long or re.search(r'://[^/\s]*:[^/\s]*@', a):
            a = '•••'
        cache = bool(re.fullmatch(r'--?[\w-]*(?:key|token|secret|password|pwd)', a, re.I))
        R.append(re.sub(r'((?:key|token|secret|password|pwd)=).+', r'\1•••', a, flags=re.I))
    return ' '.join(R)


def liste():
    v = lis()
    S = []
    for n, s in _serveurs_bruts(v).items():
        manque = _remplit(s, v['valeurs'])[1]
        S.append({'nom': n, 'actif': s['actif'], 'plugin': s['plugin'], 'distant': s['config']['type'] != 'stdio', 'ou': _montre(s['config']), 'prives': sorted([*(s['config'].get('env') or {}), *(s['config'].get('headers') or {})]), 'manque': manque})
    fiche = lambda n, x: {'nom': n, **{k: x.get(k) for k in ('desc', 'actif', 'source', 'enleve', 'contenu', 'agents')}}
    return {'skills': [fiche(n, x) for n, x in sorted(v['skills'].items())], 'plugins': [fiche(n, x) for n, x in sorted(v['plugins'].items())], 'serveurs': sorted(S, key=lambda s: s['nom'])}


def annonce(d):
    "La question a poser quand Claude veut changer une extension. Un telechargement y dit sa taille."
    a, n = d.get('action'), str(d.get('nom') or '')
    if a == 'ajouter':
        try:
            s, L = _choisis(d.get('source', ''), d.get('elements'))
            x = tr('ajouter ', 'add ') + ', '.join(f"{'la skill' if e['genre'] == 'skill' else 'le plugin'} {e['nom']}" if config.langue() == 'fr' else f"the {e['genre']} {e['nom']}" for e in L[:3]) + (tr(f' et {len(L) - 3} autres', f' and {len(L) - 3} more') if len(L) > 3 else '')
            return x + (tr(', à télécharger, ', ', a download of ') + taille(sum(e['taille'] for e in L)) if s.telecharge else '')
        except ValueError:
            return tr('ajouter une extension', 'add an extension')
    return {'ecrire': tr(f'créer la skill {n}', f'create the skill {n}'), 'serveur': tr(f'ajouter le serveur {n}, qui pourra agir en ton nom', f'add the server {n}, which may act on your behalf'), 'activer': tr(f'activer {n}', f'enable {n}'), 'desactiver': tr(f'désactiver {n}', f'disable {n}'),
            'enlever': tr(f'supprimer {n} de mes extensions', f'delete {n} from my extensions')}.get(a, tr('changer mes extensions', 'change my extensions'))

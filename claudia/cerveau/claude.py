"""Une session Claude Code permanente, reliee par des lignes JSON : une question entre, le texte sort au fil de l'ecriture.

Elle utilise l'installation et la connexion Claude Code de la personne (« claude auth login »), jamais une cle API.
Les reglages, hooks et autorisations de Claude Code ne sont pas charges, ni ceux des extensions : chaque outil passe par claudia.cerveau.droits."""
import glob
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from claudia import config, extensions, systeme
from claudia.config import tr
from claudia.systeme import SANS_FENETRE

OUTILS = 'Bash,Read,Edit,Write,NotebookEdit,Glob,Grep,WebSearch,WebFetch,Task'


_versions = {}


def version(exe):
    "(2, 1, 354), lue dans le chemin quand il la donne, sinon demandee une fois au programme."
    vrai = Path(exe).resolve()
    m = re.search(r'(?:claude[\\/]versions|claude-code)[\\/](\d+)\.(\d+)\.(\d+)', str(vrai))
    if not m:
        try:
            cle = str(vrai), vrai.stat().st_mtime_ns
            if cle not in _versions:
                _versions[cle] = subprocess.run([exe, '--version'], capture_output=True, text=True, errors='replace', timeout=15, env=environnement(), creationflags=SANS_FENETRE).stdout
            m = re.match(r'(\d+)\.(\d+)\.(\d+)', _versions[cle])
        except (OSError, subprocess.SubprocessError):
            pass
    return tuple(map(int, m.groups())) if m else (0, 0, 0)


def programme():
    """Chemin du programme claude : CLAUDIA_CLAUDE, sinon le plus recent entre le PATH, l'installation habituelle et celui de l'application Claude.
    Les nouveaux modeles demandent souvent une version recente."""
    x = os.environ.get('CLAUDIA_CLAUDE')
    if x:
        return x
    L = [shutil.which('claude'), str(Path.home() / '.local' / 'bin' / ('claude.exe' if systeme.WINDOWS else 'claude'))]
    if systeme.WINDOWS:
        bases = [os.environ.get('APPDATA', ''), os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Packages', 'Claude_*', 'LocalCache', 'Roaming')]
    else:
        bases = [os.environ.get('XDG_CONFIG_HOME') or str(Path.home() / '.config')]
    for b in bases:
        L += glob.glob(os.path.join(b, 'Claude', 'claude-code', '*', '*', 'claude.exe' if systeme.WINDOWS else 'claude'))
    L = [p for p in dict.fromkeys(L) if p and os.path.isfile(p) and os.access(p, os.X_OK)]
    return max(L, key=version) if len(L) > 1 else L[0] if L else None


def environnement():
    "Sans cle API ni reglage herite d'une autre session Claude : seule la connexion de la personne peut servir."
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(('ANTHROPIC_', 'CLAUDE_', 'CLAUDECODE'))}


def connecte(exe=None):
    "Vrai, faux, ou None si le programme claude est introuvable."
    exe = exe or programme()
    if not exe:
        return None
    try:
        r = subprocess.run([exe, 'auth', 'status'], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=30, env=environnement(), creationflags=SANS_FENETRE)
        return bool(json.loads(r.stdout).get('loggedIn'))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def serveurs_perso():
    "Serveurs MCP que la personne a installes dans Claude Code."
    try:
        S = json.loads((Path.home() / '.claude.json').read_text(encoding='utf8')).get('mcpServers')
        return S if isinstance(S, dict) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def regles():
    """Claude Code accepte seul les simples lectures, sans poser de question. Ces regles l'obligent a en poser une pour les secrets d'un projet,
    et lui ferment les fichiers de Claudia (« // » : chemin complet)."""
    d = '//' + config.DONNEES.as_posix().lstrip('/')
    prives = ('app.json*', 'reglages.json*', 'services.json*', 'partage-ecran.json*', 'extensions.json*', 'claudia.db*', '*.log', 'sessions/**', 'fenetre/**')
    return {'disableAllHooks': True, 'disableSkillShellExecution': True, 'disableBundledSkills': True, 'permissions': {'deny': [f'{o}({d}/{p})' for p in prives for o in ('Read', 'Edit')],
                            'ask': [f'Read({p})' for p in ('**/.env', '**/.env.*', '**/.netrc', '**/id_rsa', '**/id_ed25519', '~/.ssh/**', '~/.aws/**', '~/.gnupg/**')]
                            + [f'Bash(*{m}*)' for m in ('.env', '.ssh', '.aws', '.gnupg', '.netrc', 'id_rsa', 'id_ed25519')] if config.lis('garde') else []}}  # droits.py trie ensuite


def commande(exe, consignes, modele, effort, origine, session=None, reprise=False):
    "session : numero sous lequel Claude Code garde la memoire de cette session, pour la reprendre. Sans lui, rien n'est garde."
    d = Path(config.chemin('sessions'))
    d.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k.startswith('CLAUDIA_')}
    S = {'claudia': {'command': systeme.python(), 'args': ['-m', 'claudia.cerveau.outils'], 'env': {**env, 'CLAUDIA_ORIGINE': origine, 'PYTHONPATH': str(config.RACINE), 'PYTHONIOENCODING': 'utf-8'}, 'alwaysLoad': True}}
    perso = serveurs_perso()
    dossiers, ajoutes = extensions.pour_claude()
    S.update({n: c for n, c in {**ajoutes, **{n: perso[n] for n in config.lis('mcp') if n in perso}}.items() if n != 'claudia'})
    outils = OUTILS + (',Skill' if dossiers else '') + (',ToolSearch' if len(S) > 1 else '')  # ToolSearch : les outils des serveurs ajoutes n'alourdissent pas chaque question
    nom = re.sub(r'\W', '_', origine)
    f, g = d / f'{nom}.mcp.json', d / f'{nom}.md'
    f.touch(mode=0o600)
    f.write_text(json.dumps({'mcpServers': S}), encoding='utf8')
    g.write_text(consignes, encoding='utf8')
    return [exe, '-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--include-partial-messages', '--model', modele, *(('--effort', effort) if effort else ()),
            '--append-system-prompt-file', str(g), '--tools', outils, '--strict-mcp-config', '--mcp-config', str(f), '--permission-mode', 'default', '--permission-prompt-tool', 'stdio',
            '--settings', json.dumps(regles()), '--setting-sources', '', *(('--resume' if reprise else '--session-id', session) if session else ('--no-session-persistence',)), *([x for d in dossiers for x in ('--plugin-dir', d)] or ['--disable-slash-commands'])]


class Session:
    """Le processus Claude. Les evenements utiles arrivent dans la file :
    ('texte', x), ('outil', {id, nom}), ('usage', {id, nom, entree}), ('retour', {id, ok}), ('message', None), ('fin', resultat), ('mort', raison).
    demande_droit(outil, entree, repond) est appele pour chaque outil qui demande un accord ; il renvoie un numero de question ou None."""

    def __init__(self, dossier, cmd, demande_droit, journal=lambda m: None, annule=lambda i: None):
        self.dossier, self.journal, self.demande_droit, self.annule = str(dossier), journal, demande_droit, annule
        self.file, self.tours, self.infos, self.questions, self.ecrit, self.attendus, self.pose = queue.Queue(), 0, {}, {}, threading.Lock(), {}, threading.RLock()
        self.erreurs = open(config.chemin('claude-erreurs.log'), 'a', encoding='utf8')
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.erreurs, cwd=self.dossier, env=environnement(), creationflags=SANS_FENETRE)
        threading.Thread(target=self._lit, daemon=True).start()

    def vivante(self):
        return self.p.poll() is None

    def _envoie(self, d):
        with self.ecrit:
            self.p.stdin.write((json.dumps(d, ensure_ascii=False) + '\n').encode('utf8'))
            self.p.stdin.flush()

    def demande(self, texte, images=()):
        "images : [(type, donnees en base64)]"
        self.tours += 1
        c = [{'type': 'image', 'source': {'type': 'base64', 'media_type': m, 'data': b}} for m, b in images] + [{'type': 'text', 'text': texte}] if images else texte
        self._envoie({'type': 'user', 'message': {'role': 'user', 'content': c}, 'parent_tool_use_id': None})

    def controle(self, quoi, delai=10, **k):
        "Demande a Claude Code lui-meme (etat des serveurs, connexion), sans question a Claude."
        i, q = f'ctl-{time.time_ns()}', queue.Queue()
        self.attendus[i] = q
        try:
            self._envoie({'type': 'control_request', 'request_id': i, 'request': {'subtype': quoi, **k}})
            r = q.get(timeout=delai)
        except (queue.Empty, OSError, ValueError):
            raise OSError(tr('Claude Code ne répond pas.', 'Claude Code is not answering.')) from None
        finally:
            self.attendus.pop(i, None)
        if r.get('subtype') != 'success':
            raise OSError(str(r.get('error') or quoi)[:300])
        return r.get('response') or {}

    def interrompt(self):
        with self.pose:
            for i in list(self.questions.values()):
                self.annule(i)
            self.questions.clear()
        self._envoie({'type': 'control_request', 'request_id': f'stop-{time.time_ns()}', 'request': {'subtype': 'interrupt'}})

    def ferme(self):
        for i in list(self.questions.values()):
            self.annule(i)
        try:
            self.p.stdin.close()
            self.p.wait(1.5)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            systeme.tue(self.p.pid)
            try:
                self.p.wait(3)
            except subprocess.TimeoutExpired:
                pass
        self.erreurs.close()

    def _droit(self, e):
        rid, r = e['request_id'], e.get('request') or {}
        if r.get('subtype') != 'can_use_tool':
            return self._envoie({'type': 'control_response', 'response': {'subtype': 'error', 'request_id': rid, 'error': 'non pris en charge'}})
        entree = r.get('input') or {}

        def repond(accord, raison, decision):
            self.questions.pop(rid, None)
            self.file.put(('decision', {'id': r.get('tool_use_id'), 'decision': decision}))
            x = {'behavior': 'allow', 'updatedInput': entree} if accord else {'behavior': 'deny', 'message': raison}
            try:
                self._envoie({'type': 'control_response', 'response': {'subtype': 'success', 'request_id': rid, 'response': x}})
            except (OSError, ValueError):
                pass  # session deja fermee
        with self.pose:  # une interruption au meme instant doit trouver la question
            i = self.demande_droit(r.get('tool_name', ''), entree, repond)
            if i is not None:
                self.questions[rid] = i

    def _lit(self):
        for ligne in self.p.stdout:
            try:
                e = json.loads(ligne)
                self._evenement(e)
            except (ValueError, KeyError, TypeError, OSError) as x:
                self.journal(f'ligne de Claude ignoree : {x!r}')
        self.p.stdout.close()
        self.file.put(('mort', f'code {self.p.wait()}'))

    def _evenement(self, e):
        t = e.get('type')
        if t == 'stream_event':
            v = e.get('event') or {}
            if e.get('parent_tool_use_id'):
                return  # un sous-agent parle a Claude, pas a la personne
            if v.get('type') == 'content_block_delta' and (v.get('delta') or {}).get('type') == 'text_delta':
                self.file.put(('texte', v['delta']['text']))
            elif v.get('type') == 'content_block_start' and (v.get('content_block') or {}).get('type') == 'tool_use':
                self.file.put(('outil', {'id': v['content_block'].get('id'), 'nom': v['content_block'].get('name', '')}))
            elif v.get('type') == 'message_stop':
                self.file.put(('message', None))
        elif t == 'control_response':
            q = self.attendus.get((e.get('response') or {}).get('request_id'))
            if q:
                q.put(e['response'])
        elif t == 'control_request':
            self._droit(e)
        elif t == 'control_cancel_request':
            i = self.questions.pop(e.get('request_id'), None)
            if i is not None:
                self.annule(i)
        elif t in ('assistant', 'user'):
            c = (e.get('message') or {}).get('content')
            for b in c if isinstance(c, list) else ():
                if b.get('type') == 'tool_use':
                    self.file.put(('usage', {'id': b.get('id'), 'nom': b.get('name', ''), 'entree': b.get('input') or {}}))
                elif b.get('type') == 'tool_result':
                    self.file.put(('retour', {'id': b.get('tool_use_id'), 'ok': not b.get('is_error')}))
        elif t == 'system' and e.get('subtype') == 'init':
            self.infos = {'modele': e.get('model'), 'outils': len(e.get('tools') or []), 'serveurs': {s.get('name'): s.get('status') for s in e.get('mcp_servers') or []}}
            for n, etat in self.infos['serveurs'].items():
                if etat not in ('connected', 'pending'):
                    self.journal(f'erreur serveur MCP {n} : {etat}')
        elif t == 'system' and e.get('subtype') == 'api_retry':
            self.journal(f"nouvel essai {e.get('attempt')}, {e.get('error')}")
        elif t == 'result':
            self.file.put(('fin', e))

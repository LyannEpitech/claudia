"""Ce que Claude a le droit de faire, et a qui demander.

Trois modes : « libre » (tout, sauf l'irreversible si le garde-fou est actif), « demander » (accord avant chaque modification), « lecture » (rien ne change).
Claude Code pose sa question pour tout outil qui n'est pas une simple lecture ; la reponse part d'ici.
Le garde-fou reconnait les commandes courantes. C'est un filet contre une phrase mal comprise, pas une barriere contre un programme malveillant."""
import itertools
import os
import re
import threading
import time
from pathlib import Path

from claudia import config, extensions, installation
from claudia.config import tr

A_ELLE = 'mcp__claudia__'  # les outils de Claudia
DELAI = 600  # secondes : sans reponse, c'est non
SURS = {'Skill', 'WebSearch', 'WebFetch', 'Read', 'Glob', 'Grep', 'Task', 'TodoWrite', 'ToolSearch', 'LS'}
EDITEURS = {'Edit', 'Write', 'NotebookEdit', 'MultiEdit'}
_DEBUT = r'(?:^|[;&|(`]|\$\(|\b(?:then|do|else|env|nohup|time|xargs)\b)\s*(?:\w+=\S*\s+)*'
IRREVERSIBLE = [(re.compile(_DEBUT + m, re.I | re.M), fr, en) for m, fr, en in (
    (r'(?:sudo|doas|su|pkexec|runas)\b', 'lancer une commande administrateur', 'run an administrator command'),
    (r'git\s+(?:-\S+\s+(?:[^-\s]\S*\s+)?)*push\b', 'pousser sur le dépôt distant', 'push to the remote repository'),
    (r'git\s+(?:-\S+\s+(?:[^-\s]\S*\s+)?)*(?:reset\s+.*--hard|clean\s+.*-\w*f|checkout\s+(?:.*\s)?--?(?:\s|f\b)|checkout\s+\.|restore\b|branch\s+.*-D\b|stash\s+(?:drop|clear)|filter-branch|rebase\b)', 'effacer du travail dans Git', 'discard work in Git'),
    (r'(?:rm|rmdir|shred|unlink|del|erase|rd|Remove-Item)\b', 'supprimer des fichiers', 'delete files'),
    (r'(?:npm|pnpm|yarn|bun)\s+publish\b|(?:twine\s+upload|cargo\s+publish|gem\s+push|docker\s+push)\b', 'publier un paquet', 'publish a package'),
    (r'gh\s+(?:pr\s+(?:create|merge|close|comment|review)|issue\s+(?:create|close|comment|delete)|release|repo\s+(?:create|delete|edit|archive)|workflow\s+run|secret)\b|gh\s+api\b[^;|&\n]*\s(?:(?:-X\s*|--method[\s=]+)(?!GET\b)\w|(?:-f|--field|--raw-field|--input)(?:[\s=]|$))', 'agir sur GitHub', 'act on GitHub'),
    (r'(?:dd|mkfs\S*|fdisk|parted|shutdown|reboot|poweroff|halt|format|diskpart)\b', 'toucher au système', 'touch the system'),
    (r'(?:kill|pkill|killall|taskkill|systemctl|launchctl|Stop-Process)\b', 'arrêter des programmes', 'stop programs'),
    (r'(?:ssh|scp|sftp|rsync|kubectl|terraform|ansible\S*|aws|gcloud|az|vercel|netlify|wrangler|fly|flyctl|heroku)\b', 'agir sur une machine ou un service distant', 'act on a remote machine or service'),
    (r'(?:apt|apt-get|dnf|yum|pacman|snap|flatpak|brew|winget|choco)\s+(?:\S+\s+)*(?:install|remove|purge|upgrade|-S\S*|-R\S*)\b', 'installer ou enlever un logiciel', 'install or remove software'),
    (r'(?:crontab\b(?!\s+-l\b)|chmod\s+.*-\w*R|chown)\b', "changer des droits ou des tâches programmées", 'change permissions or scheduled jobs'),
)] + [
    (re.compile(r'\b(?:curl|wget)\b[^|;&]*\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b|\biwr\b.*\|\s*iex\b', re.I), 'exécuter un script venu d\'Internet', 'run a script from the Internet'),
    (re.compile(r'\bcurl\b[^|;&\n]*\s(?:-[a-zA-Z]*X\s*[\'"]?(?!GET\b|HEAD\b)\w|--request[\s=]+(?!GET\b|HEAD\b)|-[a-zA-Z]*[dFT](?:\b|[@\'"])|--(?:data|form|json|upload-file))'), 'envoyer des données sur Internet', 'send data to the Internet'),
    (re.compile(r'\bfind\b.*\s-(?:delete|exec\s+rm)\b'), 'supprimer des fichiers', 'delete files'),
    (re.compile(r'\b(?:drop\s+(?:table|database|schema)|truncate\s+table)\b', re.I), 'effacer une base de données', 'erase a database'),
]
SERVICE = re.compile(r'(?:^|[_-])(?:send|delete|remove|destroy|drop|purge|trash|archive|publish|post|pay|purchase|buy|order|refund|charge|transfer|invite|share|merge|deploy|cancel|revoke|reply|forward)(?:$|[_-])')
SENSIBLES = re.compile(r'(?:^|/)(?:\.env(?:\..+)?|\.ssh|\.gnupg|\.aws|\.netrc|\.bashrc|\.zshrc|\.profile|\.gitconfig|id_[a-z0-9]+|authorized_keys)(?:/|$)')


INTERPRETE = re.compile(r'\b(?:(?:ba|z|da|k|fi|c|tc)?sh|eval|source|xargs|parallel|watch|pwsh|powershell|cmd)\b|-exec\b', re.I)
CITE = re.compile(r"""(?P<avant>^|.)(?:'(?P<s>[^']*)'|"(?P<d>(?:\\.|[^"\\])*)")""", re.S)


def ce_qui_s_execute(c):
    """La commande sans le contenu de ses textes : chercher « terraform » dans un fichier n'est pas lancer terraform.

    Prudence : si un interpreteur est la (bash -c, xargs...), ou si le texte contient $(...) ou `...`, tout est lu."""
    c = c.replace('\\\n', ' ')
    if len(c) * (c.count('"') + c.count("'") + c.count('<<')) > 2e7:  # demesuree : lue telle quelle, sans y passer des secondes
        return c

    def document(m):  # <<EOF ... EOF
        return m[0] if not m[1] and re.search(r'\$\(|`', m[3]) else m[0][:m.start(3) - m.start()].replace('\n', ' ') + '\n'

    def texte(m):
        x = m['s'] if m['s'] is not None else m['d']
        if m['s'] is None and re.search(r'\$\(|`', x):
            return m[0]
        # « "rm" x » ou « r'm' x » reste une commande : seul un argument separe est neutralise
        return m['avant'] + (re.sub(r'[;&|(){}`\n]|\b(?:then|do|else|env|nohup|time|xargs)\b', '·', x) if m['avant'] and m['avant'] in ' \t=:' else x)
    vue = CITE.sub(texte, re.sub(r"""<<-?\s*(['"]?)(\w+)\1[^\n]*\n(.*?)(?:^\s*\2\s*$|\Z)""", document, c, flags=re.S | re.M))
    if INTERPRETE.search(vue):  # ses textes sont peut-etre des commandes : chacun est lu comme tel
        return '\n'.join([c, *(m['s'] if m['s'] is not None else m['d'] for m in CITE.finditer(c))])
    return vue


def dedans(chemin, dossier):
    try:
        p = Path(os.path.expanduser(chemin))
        return (p if p.is_absolute() else Path(dossier) / p).resolve().is_relative_to(Path(dossier).resolve())
    except (OSError, ValueError):
        return False


def interdit(outil, d, dossier):
    "Les propres fichiers de Claudia (cle locale, reglages, base) : Claude pourrait s'y accorder des droits. Jamais, dans aucun mode."
    prive = config.DONNEES
    lisibles = [prive / 'extensions' / x for x in ('perso', 'plugins')]  # une skill renvoie a ses propres fichiers
    if outil in ('Bash', 'PowerShell'):
        c = os.path.expandvars(str(d.get('command', '')).replace('~', str(Path.home())))
        reste = c if '..' in c else c.replace(str(prive / 'espace'), '').replace(str(lisibles[0]), '').replace(str(lisibles[1]), '')
        return str(prive) in reste or bool(re.search(r'\bapp\.json\b.*\bcle\b|X-Claudia-Cle|/api/(?:permission|reglages|extension\w*)\b|\bclaudia\.(?:client|config|cerveau|serveur|extensions)\b', reste))
    f = d.get('file_path') or d.get('notebook_path') or d.get('path')
    if f and outil in ('Read', 'Glob', 'Grep') and any(dedans(str(f), x) for x in lisibles):
        return False
    return bool(f) and dedans(str(f), prive) and not dedans(str(f), prive / 'espace') or bool(f) and str(f).startswith('~') and dedans(os.path.expanduser(str(f)), prive)


def danger(outil, d, dossier):
    "Ce que l'action a d'irreversible, en quelques mots, ou None."
    if outil in ('Bash', 'PowerShell'):
        c = str(d.get('command', ''))
        vue = ce_qui_s_execute(c)
        for m, fr, en in IRREVERSIBLE:
            if m.search(c if m is IRREVERSIBLE[-1][0] else vue):  # du SQL est toujours dans un texte
                return tr(fr, en)
        if str(config.DONNEES / 'extensions') in os.path.expandvars(c.replace('~', str(Path.home()))):
            return tr("lancer un programme d'une extension", 'run a program from an extension')
        if any(SENSIBLES.search(m) for m in re.split(r'[\s;|&<>"\'=()]+', c.replace('\\', '/'))):
            return tr('toucher à un fichier sensible', 'touch a sensitive file')
        return None
    if outil in EDITEURS:
        f = str(d.get('file_path') or d.get('notebook_path') or '')
        if not dedans(f, dossier):
            return tr('écrire hors du projet', 'write outside the project')
        if SENSIBLES.search(f.replace('\\', '/')):
            return tr('modifier un fichier sensible', 'change a sensitive file')
    if outil.startswith('mcp__') and not outil.startswith('mcp__claudia__'):
        s, _, n = outil[5:].partition('__')
        if SERVICE.search(re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', n).lower()):
            return tr(f"agir sur {s.replace('_', ' ')} avec « {n.replace('_', ' ')} »", f"act on {s.replace('_', ' ')} with \"{n.replace('_', ' ')}\"")
    return None


def resume(outil, d):
    "L'action en une ligne, pour l'ecran."
    if outil in ('Bash', 'PowerShell'):
        return str(d.get('command', ''))[:300]
    if outil in EDITEURS or outil == 'Read':
        return str(d.get('file_path') or d.get('notebook_path') or '')
    if outil.startswith('mcp__'):
        s, _, n = outil[5:].partition('__')
        x = ', '.join(f'{k} : {v}' for k, v in d.items())
        return (n if s == 'claudia' else f'{s} · {n}') + (f' ({x[:200]})' if x else '')
    return str(d.get('query') or d.get('url') or d.get('pattern') or d.get('description') or '')[:300]


def pouvoir(outil, d):
    """Ce qu'un outil de Claudia changerait a ses propres pouvoirs ou effacerait pour de bon, en quelques mots, ou None.
    Toujours l'accord de la personne, dans tous les modes : un texte lu quelque part ne doit pas pouvoir l'obtenir."""
    n = outil.removeprefix(A_ELLE)
    if n == 'extension':
        return extensions.annonce(d)
    if n == 'commande_projet' and str(d.get('commande') or '').strip():
        return tr(f"ajouter la commande « {str(d.get('nom', ''))[:40]} », qui lance {str(d['commande'])[:80]}", f"add the command \"{str(d.get('nom', ''))[:40]}\", which runs {str(d['commande'])[:80]}")
    if n == 'regler':
        try:
            return config.elargit(str(d.get('nom')), config.comprend(str(d.get('nom')), d.get('valeur')))
        except (ValueError, TypeError, KeyError):
            return None  # l'outil refusera, en disant pourquoi
    if n == 'conversation_effacer':
        return tr('effacer toute notre conversation', 'erase our whole conversation')
    if n == 'installer' and d.get('etape') in installation.ETAPES:
        return tr('télécharger : ', 'download: ') + installation.annonce(d['etape'])
    if n == 'service' and d.get('nom') == 'tout':
        return tr('me relancer. Les commandes lancées seront coupées, pas les tâches de fond', 'restart. Running commands will be cut, not background tasks')
    return None


def phrase(outil, d, grave=None):
    "La question, telle qu'elle est dite."
    if outil.startswith(A_ELLE) and pouvoir(outil, d):
        x = pouvoir(outil, d)
    elif grave:
        x = grave
    elif outil in EDITEURS:
        x = tr(f"modifier {Path(str(d.get('file_path') or d.get('notebook_path') or '')).name}", f"change {Path(str(d.get('file_path') or d.get('notebook_path') or '')).name}")
    elif outil in ('Bash', 'PowerShell'):
        x = tr('lancer une commande', 'run a command')
    else:
        x = tr('utiliser ', 'use ') + outil.rsplit('__', 1)[-1].replace('_', ' ')
    return tr(f'Je peux {x} ?', f'May I {x}?')


def but(outil, d):
    "A quoi sert la commande, d'apres Claude. La commande elle-meme reste a l'ecran : lue a voix haute, elle n'apprend rien."
    if outil not in ('Bash', 'PowerShell'):
        return ''
    x = ' '.join(str(d.get('description') or '').replace('`', '').split()).rstrip('.')
    if not x:
        return tr('Claude ne dit pas à quoi elle sert : regarde-la à l\'écran.', 'Claude does not say what it is for: check it on screen.')
    return tr('But : ', 'Purpose: ') + (x[:160].rsplit(' ', 1)[0] + '…' if len(x) > 160 else x + '.')


class Droits:
    def __init__(self, bus, dit=lambda x: None, note=lambda **k: None):
        self.bus, self.dit, self.note = bus, dit, note
        self.n, self.L, self.verrou = itertools.count(int(time.time())), {}, threading.RLock()

    def avis(self, outil, d, dossier):
        "('oui'|'non'|'demande', danger) selon les reglages."
        mode, grave = config.lis('permission'), danger(outil, d, dossier)
        if not outil.startswith(A_ELLE) and interdit(outil, d, dossier):
            return 'non', None
        if outil == 'Read' and SENSIBLES.search(str(d.get('file_path', '')).replace('\\', '/')) and config.lis('garde'):
            return 'demande', tr('lire un fichier sensible', 'read a sensitive file')
        if outil.startswith(A_ELLE) and pouvoir(outil, d):
            return ('non' if mode == 'lecture' and outil.removeprefix(A_ELLE) in ('extension', 'commande_projet', 'installer') else 'demande'), None
        if outil in SURS or outil.startswith(A_ELLE):
            return 'oui', None
        if mode == 'lecture':
            return 'non', None
        if mode == 'demander' or grave and config.lis('garde'):
            return 'demande', grave
        return 'oui', None

    def juge(self, outil, d, dossier, origine, repond):
        "Decide, ou pose la question. repond(accord, raison, decision) est appele une seule fois. Renvoie le numero de la question, ou None."
        a, grave = self.avis(outil, d, dossier)
        if a == 'oui':
            repond(True, '', 'auto')
            return None
        if a == 'non':
            repond(False, tr("Ce sont les fichiers privés de Claudia : accès refusé.", "These are Claudia's private files: access denied.") if interdit(outil, d, dossier) else tr('Mode lecture seule : la personne ne veut aucune modification. Dis ce que tu aurais fait.', 'Read-only mode: the person wants no change. Say what you would have done.'), 'refus')
            return None
        return self.pose(outil, d, dossier, origine, repond, grave)

    def pose(self, outil, d, dossier, origine, repond, grave=None):
        with self.verrou:
            i = next(self.n)
            q = {'id': i, 't': time.time(), 'outil': outil, 'resume': resume(outil, d), 'detail': allege(d), 'danger': grave, 'phrase': phrase(outil, d, grave), 'but': but(outil, d), 'origine': origine, 'dossier': Path(dossier).name}
            self.L[i] = (q, repond)
        self.bus.dit('permission', **q)
        self.dit(f"{q['phrase']} {q['but']}".strip())
        minuteur = threading.Timer(DELAI, lambda: self.reponds(i, False, tr('Pas de réponse.', 'No answer.')))
        minuteur.daemon = True
        minuteur.start()
        return i

    def reponds(self, i, accord, raison=''):
        with self.verrou:
            x = self.L.pop(i, None)
        if not x:
            return False
        x[1](accord, raison or ('' if accord else tr("La personne a refusé. N'essaie pas autrement ; demande-lui ce qu'elle préfère.", 'The person refused. Do not try another way; ask what they prefer.')), 'accord' if accord else 'refus')
        self.bus.dit('permission_fin', id=i, accord=accord)
        return True

    def annule(self, i):
        "Question devenue inutile (Claude interrompu)."
        with self.verrou:
            x = self.L.pop(i, None)
        if x:
            self.bus.dit('permission_fin', id=i, accord=None)

    def en_attente(self, origine=None):
        with self.verrou:
            return [q for q, _ in self.L.values() if origine is None or q['origine'] == origine]


def allege(d, n=6000):
    "Copie d'une demande, avec les longs textes coupes."
    return {k: (v[:n] + '…' if isinstance(v, str) and len(v) > n else v) for k, v in d.items()}

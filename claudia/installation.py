"""Ce qu'il faut a Claudia et qui manque peut-etre : Claude Code, Git, la voix, la transcription. Chaque etape est annoncee avec sa taille et demande un accord."""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from claudia import config, services, systeme
from claudia.cerveau import claude
from claudia.config import tr

WHISPER = {'tiny': 78, 'base': 148, 'small': 465, 'medium': 1530}  # Mo


def _hf():
    return Path(os.environ.get('HF_HUB_CACHE') or Path(os.environ.get('HF_HOME') or Path.home() / '.cache' / 'huggingface') / 'hub')


def modele_whisper():
    "Le modele de transcription est-il deja sur ce PC ?"
    return any((_hf() / f"models--Systran--faster-whisper-{config.lis('whisper')}").glob('snapshots/*/model.bin'))


def installe_claude():
    "L'installateur officiel d'Anthropic, tel quel : il verifie l'empreinte de ce qu'il telecharge. Rien d'administrateur."
    n = 'install.ps1' if systeme.WINDOWS else 'install.sh'
    r = urllib.request.Request('https://claude.ai/' + n, headers={'User-Agent': 'curl/8'})
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / n
        f.write_bytes(urllib.request.urlopen(r, timeout=60).read())
        c = ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(f)] if systeme.WINDOWS else ['bash', str(f)]
        # Lancee depuis PowerShell 7, Claudia herite de ses modules, que l'ancien PowerShell ne sait pas charger
        env = {k: v for k, v in claude.environnement().items() if k.upper() != 'PSMODULEPATH'}
        raise SystemExit(subprocess.run(c, stdin=subprocess.DEVNULL, env=env).returncode)


def _git():
    "La commande qui installe Git ici, ou None. Le mot de passe se tape dans la fenetre du systeme, jamais dans Claudia."
    if systeme.WINDOWS:
        return ['winget', 'install', '--id', 'Git.Git', '-e', '--source', 'winget', '--silent', '--accept-source-agreements', '--accept-package-agreements'] if shutil.which('winget') else None
    for x, c in (('apt-get', ['apt-get', 'install', '-y', 'git']), ('dnf', ['dnf', 'install', '-y', 'git']), ('pacman', ['pacman', '-S', '--noconfirm', 'git']), ('zypper', ['zypper', '-n', 'install', 'git'])):
        if shutil.which(x) and shutil.which('pkexec'):
            return ['pkexec', *c]


def presente(etape):
    if etape == 'claude':
        return bool(claude.programme())
    if etape == 'git':
        return bool(shutil.which('git'))
    if etape == 'dependances':
        return all(importlib.util.find_spec(m) for m in ('faster_whisper', 'piper_tts'))
    return config.fichier_voix().exists() if etape == 'voix' else modele_whisper()


ETAPES = {  # nom : (texte, Mo, commande, dossier qui grossit)
    'claude': (lambda: tr("Claude Code, avec l'installateur officiel d'Anthropic, depuis claude.ai", "Claude Code, with Anthropic's official installer, from claude.ai"), lambda: 330,
               lambda: [systeme.python(), '-c', 'from claudia.installation import installe_claude; installe_claude()'], lambda: Path.home() / '.claude' / 'downloads'),
    'git': (lambda: tr('Git, avec le gestionnaire de paquets du système, qui peut demander ton mot de passe', "Git, with the system's package manager, which may ask for your password"), lambda: 70 if systeme.WINDOWS else 10,
            _git, lambda: None),
    'dependances': (lambda: tr('Bibliothèques Python, depuis pypi.org', 'Python libraries, from pypi.org'), lambda: 450,
                    lambda: [systeme.python(), '-m', 'pip', 'install', '-r', str(config.RACINE / 'requirements.txt')], lambda: None),
    'voix': (lambda: tr('Voix Piper, depuis huggingface.co', 'Piper voice, from huggingface.co'), lambda: 63,
             lambda: [systeme.python(), '-m', 'piper_tts.download_voices', config.VOIX[config.langue()], '--download-dir', config.chemin('modeles')], lambda: Path(config.chemin('modeles'))),
    'whisper': (lambda: tr(f"Modèle de transcription Whisper {config.lis('whisper')}, depuis huggingface.co", f"Whisper {config.lis('whisper')} transcription model, from huggingface.co"), lambda: WHISPER[config.lis('whisper')],
                lambda: [systeme.python(), '-c', f"from faster_whisper import download_model; download_model({config.lis('whisper')!r})"], lambda: _hf() / f"models--Systran--faster-whisper-{config.lis('whisper')}"),
}


def annonce(etape):
    x = ETAPES[etape]
    return tr(f'{x[0]()} ({x[1]()} Mo)', f'{x[0]()} ({x[1]()} MB)')


def commande(etape):
    os.makedirs(config.chemin('modeles'), exist_ok=True)
    c = ETAPES[etape][2]()
    if not c:
        raise ValueError(tr("Impossible d'ici : installe Git depuis git-scm.com.", 'Not possible from here: install Git from git-scm.com.'))
    return c


def _poids(d):
    try:
        return sum(f.stat().st_size for f in d.rglob('*') if f.is_file() and not f.is_symlink()) if d else 0
    except OSError:
        return 0


class Installation:
    "Un telechargement a la fois, suivi depuis le dashboard."

    def __init__(self, coeur):
        self.c, self.verrou, self.x = coeur, threading.Lock(), None

    def lance(self, *etapes):
        "Dans l'ordre, l'une apres l'autre. Ce qui est demande pendant un telechargement attend son tour."
        if not etapes or set(etapes) - set(ETAPES):
            raise ValueError(tr('Étape inconnue.', 'Unknown step.'))
        with self.verrou:
            if self.x and self.x['etat'] == 'en cours':
                self.x['reste'] += [e for e in etapes if e != self.x['etape'] and e not in self.x['reste']]
                return
            self.x = {'etape': etapes[0], 'etat': 'en cours', 'part': 0, 'detail': '', 'reste': list(dict.fromkeys(etapes[1:])), 'rates': {}}
        threading.Thread(target=self._tout, daemon=True).start()

    def _tout(self):
        x, voix = self.x, False
        while True:
            e = x['etape']
            ok = self._mene(e)
            if ok and e == 'claude':
                self.c.verifie_compte()
                self.c.ligne.prepare()
            voix |= ok and e in ('dependances', 'voix', 'whisper')
            if not ok:
                x['rates'][e] = x['detail']
            with self.verrou:
                if not x['reste']:
                    x.update(etat='echec' if x['rates'] else 'finie', detail=next(iter(x['rates'].values()), ''))
                    break
                x.update(etape=x['reste'].pop(0), part=0, detail='')
        self.c.bus.dit('installation', _role='page', **x)
        self.c.annonce(tr('Téléchargement terminé.', 'Download finished.') if x['etat'] == 'finie' else tr("Le téléchargement a échoué. Le détail est dans les réglages, au contrôle.", 'The download failed. Details are in Settings, under Health check.'))
        if voix and services.tourne('voix'):  # la voix prend ce qui vient d'arriver
            services.arreter(['voix'], muet=True)
            services.demarrer(['voix'], muet=True)

    def _mene(self, etape):
        x, d, total = self.x, ETAPES[etape][3](), ETAPES[etape][1]() * 1e6
        try:
            avant = _poids(d)
            with open(config.chemin('installation.log'), 'w+', encoding='utf8', errors='replace') as f:
                p = subprocess.Popen(commande(etape), cwd=config.RACINE, stdin=subprocess.DEVNULL, stdout=f, stderr=f, creationflags=systeme.SANS_FENETRE)
                while p.poll() is None:
                    x['part'] = min(.99, max(0, _poids(d) - avant) / total) if d else 0
                    self.c.bus.dit('installation', _role='page', **x)
                    time.sleep(.7)
                f.seek(0)
                L = [y for y in f.read().splitlines() if y.strip()]
            x.update(part=1, detail=(L[-1][-300:] if L else f'code {p.returncode}') if p.returncode else '')
            return not p.returncode
        except (OSError, ValueError) as e:
            x['detail'] = str(e)[:300]
            return False


class Connexion:
    """La connexion au compte se fait dans un terminal, avec le programme d'Anthropic, sans rien entre lui et la personne :
    Claudia ne voit ni page de connexion, ni code, ni jeton. Elle demande seulement ensuite a Claude Code s'il est connecte."""

    def __init__(self, coeur):
        self.c, self.fin, self.fil = coeur, 0, None

    def ouvre(self):
        exe = claude.programme()
        if not exe:
            raise ValueError(tr("Installe d'abord Claude Code.", 'Install Claude Code first.'))
        ok = systeme.terminal([exe, 'auth', 'login'], claude.environnement(), tr('Appuie sur Entrée pour fermer.', 'Press Enter to close.'))
        self.fin = time.time() + 900
        if not (self.fil and self.fil.is_alive()):
            self.fil = threading.Thread(target=self._guette, daemon=True)
            self.fil.start()
        return {'terminal': ok, 'commande': f'"{exe}" auth login' if ' ' in exe else f'{exe} auth login'}

    def _guette(self, pas=3):
        while time.time() < self.fin:
            time.sleep(pas)
            if claude.connecte():
                self.c.connecte = True
                self.c.dit_etat()
                self.c.ligne.prepare()
                self.c.annonce(tr('Ton compte Claude est connecté.', 'Your Claude account is signed in.'))
                return

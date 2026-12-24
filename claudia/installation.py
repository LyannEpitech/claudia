"""Ce que Claudia telecharge pour parler et entendre. Chaque etape est annoncee avec sa taille et demande un accord."""
import os
import subprocess
import threading
import time
from pathlib import Path

from claudia import config, services, systeme
from claudia.config import tr

WHISPER = {'tiny': 78, 'base': 148, 'small': 465, 'medium': 1530}  # Mo


def _hf():
    return Path(os.environ.get('HF_HUB_CACHE') or Path(os.environ.get('HF_HOME') or Path.home() / '.cache' / 'huggingface') / 'hub')


def modele_whisper():
    "Le modele de transcription est-il deja sur ce PC ?"
    return any((_hf() / f"models--Systran--faster-whisper-{config.lis('whisper')}").glob('snapshots/*/model.bin'))


ETAPES = {  # nom : (texte, Mo, commande, dossier qui grossit)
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
    return ETAPES[etape][2]()


def _poids(d):
    try:
        return sum(f.stat().st_size for f in d.rglob('*') if f.is_file() and not f.is_symlink()) if d else 0
    except OSError:
        return 0


class Installation:
    "Un telechargement a la fois, suivi depuis le dashboard."

    def __init__(self, coeur):
        self.c, self.verrou, self.x = coeur, threading.Lock(), None

    def lance(self, etape):
        if etape not in ETAPES:
            raise ValueError(tr('Étape inconnue.', 'Unknown step.'))
        with self.verrou:
            if self.x and self.x['etat'] == 'en cours':
                raise ValueError(tr('Un téléchargement est déjà en cours.', 'A download is already running.'))
            self.x = {'etape': etape, 'etat': 'en cours', 'part': 0, 'detail': ''}
        threading.Thread(target=self._mene, args=(etape,), daemon=True).start()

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
            x.update(etat='echec' if p.returncode else 'finie', part=1, detail=L[-1][-300:] if p.returncode and L else '')
        except OSError as e:
            x.update(etat='echec', detail=str(e)[:300])
        self.c.bus.dit('installation', _role='page', **x)
        self.c.annonce(tr('Téléchargement terminé.', 'Download finished.') if x['etat'] == 'finie' else tr("Le téléchargement a échoué. Le détail est dans les réglages, au contrôle.", 'The download failed. Details are in Settings, under Health check.'))
        if x['etat'] == 'finie' and services.tourne('voix'):  # la voix prend ce qui vient d'arriver
            services.arreter(['voix'], muet=True)
            services.demarrer(['voix'], muet=True)

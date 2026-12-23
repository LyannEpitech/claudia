"""Transcription locale rapide. Whisper calcule d'habitude sur 30 s de son ; ici la fenetre suit la duree reelle, ce qui divise l'attente."""
import os
import re

import faster_whisper.transcribe as fwt
import numpy as np
from faster_whisper import WhisperModel

from claudia import config
from claudia.config import tr

_pad, _fenetre = fwt.pad_or_trim, 3000
fwt.pad_or_trim = lambda x, length=3000, **k: _pad(x, _fenetre, **k)
COURANT = ('commit, push, pull request, merge, rebase, branche, Git, GitHub, TypeScript, JavaScript, Python, React, API, JSON, npm, build, lint, refactor, bug, backend, frontend, README, Docker, Claude Code',
           'commit, push, pull request, merge, rebase, branch, Git, GitHub, TypeScript, JavaScript, Python, React, API, JSON, npm, build, lint, refactor, bug, backend, frontend, README, Docker, Claude Code')
REPRISES = [(r'\bpouch(?:e|er|é)?\b', 'push'), (r'\bcom+it+e?s?\b(?=.*\b(?:push|git|fichiers?|branche|message|modif))', 'commit'), (r'\bp(?:ou|ô|o|u)ll?e?,? ?r[eiéê]qu?ests?\b', 'pull request'), (r'\bguit ?hub\b', 'GitHub'), (r'\bcloud ?code\b', 'Claude Code')]


class Transcription:
    def __init__(self, noms=()):
        self.noms = list(noms)
        # 4 fils : mesure plus rapide que 6, 8 ou 12 (coeurs lents, autres programmes)
        self.m = WhisperModel(config.lis('whisper'), device='cpu', compute_type='int8', cpu_threads=min(4, os.cpu_count() or 4), local_files_only=True)

    def amorce(self):
        perso = ', '.join(x for x in (config.lis('vocabulaire').strip(' ,'), ', '.join(self.noms)) if x)
        return (tr('Claudia, lance les tests du projet. ', 'Claudia, run the project tests. ') + tr(*COURANT) + (', ' + perso if perso else '') + '.')[:900]

    def _calcule(self, a, f):
        global _fenetre
        _fenetre = f
        s = list(self.m.transcribe(a, language=config.langue(), beam_size=1, temperature=0, max_new_tokens=160, vad_filter=True, initial_prompt=self.amorce(), condition_on_previous_text=False)[0])
        return ' '.join(x.text.strip() for x in s).strip(), any(x.compression_ratio > 2.2 or x.avg_logprob < -1 for x in s)

    def __call__(self, a):
        a = a * min(20, .8 / max(float(np.abs(a).max()) if a.size else 0, 1e-4))
        f = max(1000, a.size // 160 + 300)
        r, douteux = self._calcule(a, min(3000, f))
        if douteux and f < 3000:
            r, _ = self._calcule(a, 3000)
        if config.langue() == 'fr':
            for m, x in REPRISES:
                r = re.sub(m, x, r, flags=re.I)
        # Whisper recopie parfois son amorce quand il n'entend que du bruit
        return '' if len(r) > 25 and r.strip(' .').lower() in self.amorce().lower() else r

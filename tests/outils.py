"""Un coeur complet, relie au faux Claude, dans un projet Git jetable."""
import tests  # noqa: F401
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from claudia import config, projets
from claudia.cerveau import claude
from claudia.coeur import Coeur

FAUX = str(Path(__file__).with_name('faux_claude.py'))


def attends(f, delai=15, etat=lambda: ''):
    fin = time.time() + delai
    while time.time() < fin:
        r = f()
        if r:
            return r
        time.sleep(.01)
    raise AssertionError(f'rien au bout du delai {etat()}')


class AvecCoeur(unittest.TestCase):
    def setUp(self):
        if config.DONNEES != Path(tests.D).resolve():  # « claudia » importe avant « tests » : les reglages de la personne seraient ecrases
            raise RuntimeError('importer « tests » avant « claudia » : ces essais viseraient les vraies données')
        self.t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.t.cleanup)
        self.p = Path(self.t.name).resolve() / 'boutique'
        (self.p / 'tests').mkdir(parents=True)
        (self.p / 'tests/__init__.py').touch()
        (self.p / 'tests/test_a.py').write_text('import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n    def test_b(self): self.fail()\n')
        self.git('init', '-q', '-b', 'main')
        self.git('add', '-A')
        self.git('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'Premier')
        config.change(**{k: v for k, (v, _) in config.CHOIX.items()} | {'racines': [str(self.p.parent)], 'projet': str(self.p), 'assistant': False})
        projets.liste(True)
        self.c = c = Coeur(':memory:', lambda d: self.session(d, 'conversation'), self.session_tache)
        c.regard.sans_question = lambda: False  # aucun test ne regarde le vrai ecran
        c.notifie = c.ouvre_dashboard = lambda *a: None
        self.dits, vrai = [], c.dire
        c.dire = lambda x, **k: (self.dits.append(x), vrai(x, **k))[0]
        c.connecte = True
        c.rappels.demarre()
        c.ligne.demarre()
        self.addCleanup(c.ferme)

    def git(self, *a):
        return subprocess.run(['git', *a], cwd=self.p, check=True, capture_output=True, text=True).stdout

    def session(self, dossier, origine):
        return claude.Session(dossier, [sys.executable, FAUX], lambda o, d, r: self.c.droits.juge(o, d, dossier, origine, r), self.c.log, self.c.droits.annule)

    def session_tache(self, x, reprise, juge, annule, journal):
        return claude.Session(x['projet'], [sys.executable, FAUX, *(('--resume', x['session']) if reprise else ())], juge, journal, annule)

    def repos(self):
        time.sleep(.05)
        attends(lambda: not self.c.ligne.occupe and self.c.ligne.Q.empty())

    def dernier(self):
        return self.c.echanges(1)[-1]

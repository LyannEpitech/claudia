import tests  # noqa: F401
import importlib.util
import queue
import time
import unittest
from pathlib import Path
from unittest import mock

VOIX = importlib.util.find_spec('numpy') is not None
if VOIX:
    import numpy as np
    from claudia import client, config
    from claudia.voix import eveil, service


@unittest.skipUnless(VOIX, 'numpy absent')
class Ecoute(unittest.TestCase):
    def setUp(self):
        self.envois, self.textes = [], []
        for x in (mock.patch.object(client, 'demande', lambda c, d=None, *a, **k: self.envois.append((c, d)) or {}), mock.patch.object(service.systeme, 'bip', lambda *a, **k: None), mock.patch.object(service.audio, 'coupe', lambda: None)):
            x.start()
            self.addCleanup(x.stop)
        config.change(eveil=True)
        self.addCleanup(config.change, eveil=False)
        self.s = service.Service(lambda a: self.textes.pop(0))
        self.Q = queue.Queue()

    def joue(self, *L):
        "L : (genre, numero, neuf). Passe les morceaux de son au traitement."
        import threading
        threading.Thread(target=self.s.traite, args=(self.Q,), daemon=True).start()
        for g, n, neuf in L:
            self.Q.put((g, n, np.zeros(1600, np.float32), neuf))
            time.sleep(.08)
        return [d['texte'] for c, d in self.envois if c == '/api/entendu']

    def test_appel(self):
        self.textes = ['Claudia, lance les tests.']
        self.assertEqual(self.joue(('fin', 0, True)), ['lance les tests'])

    def test_pas_pour_elle(self):
        self.textes = ['On mange quoi ce soir ?', 'oui']
        self.assertEqual(self.joue(('fin', 0, True), ('fin', 1, True)), [])

    def test_oui_apres_une_question(self):
        self.s.attend_oui = time.time() + 5
        self.textes = ['Oui, vas-y.']
        self.assertEqual(self.joue(('essai', 0, True), ('fin', 0, False)), ['Oui, vas-y.'])
        self.assertEqual(self.s.attend_oui, 0)

    def test_conversation_apres_une_question(self):
        "Une phrase longue sans le mot d'appel n'est pas une reponse."
        self.s.attend_oui = time.time() + 5
        self.textes = ['Oui mais tu sais hier on en parlait déjà']
        self.assertEqual(self.joue(('fin', 0, True)), [])

    def test_eveil_ferme(self):
        config.change(eveil=False)
        self.textes = ['Claudia, lance les tests.']
        self.assertEqual(self.joue(('fin', 0, True)), [])


@unittest.skipUnless(VOIX, 'numpy absent')
class Parole(unittest.TestCase):
    def test_ordre_et_coupure(self):
        joues, etats = [], []
        with mock.patch.object(service.Parleur, '_piper', lambda s: lambda x, f: Path(f).write_text(x)), mock.patch.object(service.audio, 'joue', lambda f, va: (joues.append(Path(f).read_text()), time.sleep(.05))), mock.patch.object(service.audio, 'coupe', lambda: None):
            p = service.Parleur(etats.append)
            p.demarre()
            for x in ('un', 'deux'):
                p.dis(x)
            fin = time.time() + 5
            while p.reste and time.time() < fin:
                time.sleep(.01)
            self.assertEqual(joues, ['un', 'deux'])
            self.assertEqual(etats, ['parle', 'parle', None])
            for x in 'abcdef':
                p.dis(x)
            time.sleep(.03)
            p.coupe()
            while p.reste and time.time() < fin:
                time.sleep(.01)
            self.assertEqual(p.reste, 0)
            self.assertLess(len(joues), 5)


if __name__ == '__main__':
    unittest.main()

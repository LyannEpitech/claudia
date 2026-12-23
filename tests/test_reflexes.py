import tests  # noqa: F401
import time
import types
import unittest

from claudia import config, reflexes as r
from claudia.projets import plat


class C:
    dernier_dit = 'Bonjour.'

    def __init__(self):
        self.R, self.N, self.arrets, self.vus = [], [], 0, 0
        self.rappels = types.SimpleNamespace(ajoute=lambda q, x: self.R.append((round(q - time.time()), x)))
        self.note_ajoute, self.reglages_changes = self.N.append, lambda: None

    def arrete_tout(self):
        self.arrets += 1
        return True

    def ouvre_dashboard(self):
        self.vus += 1


class Reflexes(unittest.TestCase):
    def setUp(self):
        self.c = C()
        config.change(projet='')
        self.addCleanup(config.change, permission='libre', eveil=False)

    def test_durees(self):
        for x, s in {'dix minutes': 600, 'une heure et demie': 5400, 'deux heures trente': 9000, '45 min': 2700, 'une demi-heure': 1800, 'une heure et quart': 4500, 'twenty minutes': 1200, 'half an hour': 1800, '30 secondes': 30}.items():
            self.assertEqual(r.duree(plat(x)), s, x)
        self.assertIsNone(r.duree('bientot'))

    def test_rappels(self):
        for t, a in {"Rappelle-moi dans dix minutes d'appeler Élodie.": (600, 'appeler Élodie'), 'Rappelle-moi de sortir le four dans une demi-heure': (1800, 'sortir le four'), 'remind me in 20 minutes to stretch': (1200, 'stretch')}.items():
            self.assertTrue(r.reflexe(t, self.c), t)
            self.assertEqual(self.c.R.pop(), a)
        r.reflexe('Mets un minuteur de 5 minutes', self.c)
        self.assertEqual(self.c.R[0][0], 300)

    def test_notes(self):
        self.assertEqual(r.reflexe('Prends note : acheter du café', self.c), "C'est noté.")
        self.assertEqual(self.c.N, ['acheter du café'])

    def test_stop_et_modes(self):
        r.reflexe('Stop !', self.c)
        self.assertEqual(self.c.arrets, 1)
        for t, m in (('passe en mode lecture seule', 'lecture'), ('mode demander', 'demander'), ('mode libre', 'libre')):
            self.assertTrue(r.reflexe(t, self.c))
            self.assertEqual(config.lis('permission'), m)
        config.change(eveil=True)
        r.reflexe('coupe le micro', self.c)
        self.assertFalse(config.lis('eveil'))
        r.reflexe("Tu peux ouvrir le dashboard s'il te plaît ?", self.c)
        self.assertEqual(self.c.vus, 1)

    def test_a_claude(self):
        "Tout ce qui n'est pas exactement un ordre connu va a Claude."
        for t in ('explique ce fichier', 'pourquoi les tests échouent', 'arrête de mettre des commentaires partout dans le code', 'ouvre firefox', 'lance les tests et corrige ce qui échoue', 'rappelle-moi comment marche rebase', 'stop words in Python, what are they',
                  'note bien que', 'quelle heure est-il à Tokyo', 'mode sombre dans la page des réglages'):
            self.assertIsNone(r.reflexe(t, self.c), t)

    def test_oui_non(self):
        for t, v in {'Oui.': True, 'Oui, vas-y !': True, "d'accord": True, 'yes please': True, 'Non merci': False, 'Non, pas ça': False, 'arrête': False, 'oui mais regarde avant': None, 'quelle heure est-il': None, 'ouistiti': None}.items():
            self.assertIs(r.reponse(t), v, t)


if __name__ == '__main__':
    unittest.main()

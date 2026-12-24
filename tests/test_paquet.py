import tests  # noqa: F401
import importlib.util
import unittest

from claudia import config


def module(n):
    s = importlib.util.spec_from_file_location(n, config.RACINE / 'paquet' / f'{n}.py')
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


class Paquet(unittest.TestCase):
    def test_version_suivante(self):
        s = module('version').suivante
        for a, E, v in (('0.1.0', [], '0.1.0'), ('0.1.0', ['v0.1.0'], '0.1.1'), ('0.1.0', ['v0.1.9', 'v0.1.10', 'v0.2.4', 'essai'], '0.1.11'), ('0.2.0', ['v0.1.7'], '0.2.0'), ('1.0.0', ['v0.9.9', 'v10.0.3'], '1.0.0')):
            self.assertEqual(s(a, E), v)

    def test_version_instable(self):
        "Les preversions se suivent, repartent de 1 a chaque version, et ne changent pas le numero stable."
        s = module('version').suivante
        for E, v in ((['v0.1.0'], '0.1.1-unstable.1'), (['v0.1.0', 'v0.1.1-unstable.9', 'v0.1.1-unstable.10'], '0.1.1-unstable.11'), (['v0.1.1', 'v0.1.1-unstable.4'], '0.1.2-unstable.1')):
            self.assertEqual(s('0.1.0', E, True), v)
        self.assertEqual(s('0.1.0', ['v0.1.0', 'v0.1.1-unstable.4']), '0.1.1')

    def test_fichiers_attendus(self):
        "Le chargement de construire.py choisit le systeme courant et une empreinte complete."
        m = module('construire')
        for e in (m.EMPREINTE, m.EMPREINTE_WEBVIEW2):
            self.assertRegex(e, r'^[0-9a-f]{64}$')
        for n in ('claudia.iss', 'claudia.ico', 'notes.md', 'essai.sh', 'essai.ps1'):
            self.assertTrue((config.RACINE / 'paquet' / n).is_file(), n)


class Ouvrir(unittest.TestCase):
    def test_navigateur_en_secours_seulement(self):
        from unittest import mock
        from claudia import __main__ as m
        for possible in (True, False):
            with mock.patch.object(m.client, 'demande', return_value={}), mock.patch.object(m, 'fenetre', return_value=possible) as f, mock.patch.object(m, 'dans_navigateur') as n:
                m.ouvrir('taches/12')
                f.assert_called_once_with('taches/12')
                self.assertEqual(n.called, not possible)
                with self.assertRaises(SystemExit):
                    m.ouvrir('taches&cle=1')


if __name__ == '__main__':
    unittest.main()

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

    def test_fichiers_attendus(self):
        "Le chargement de construire.py choisit le systeme courant et une empreinte complete."
        m = module('construire')
        self.assertRegex(m.EMPREINTE, r'^[0-9a-f]{64}$')
        for n in ('claudia.iss', 'claudia.ico', 'notes.md', 'essai.sh', 'essai.ps1'):
            self.assertTrue((config.RACINE / 'paquet' / n).is_file(), n)


if __name__ == '__main__':
    unittest.main()

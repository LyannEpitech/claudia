import tests  # noqa: F401
import json
import sys
import unittest
from pathlib import Path

from claudia import config, projets
from claudia.cerveau import claude
from claudia.cerveau.decoupe import Decoupe
from claudia.executions import compte
from tests.outils import AvecCoeur, attends


class Bilans(unittest.TestCase):
    def test_outils_de_test(self):
        for x, n in {'==== 2 failed, 5 passed in 0.31s ====': (5, 2), '===== 3 passed, 1 warning in 1.2s =====': (3, 0), 'Tests:       1 failed, 7 passed, 8 total': (7, 1), '      Tests  4 passed (4)': (4, 0),
                     'test result: FAILED. 6 passed; 1 failed; 0 ignored': (6, 1), 'Ran 9 tests in 0.1s\n\nFAILED (failures=2, errors=1)': (6, 3), 'Ran 4 tests in 0.1s\n\nOK': (4, 0), 'ok  \texemple/a\t0.01s\nFAIL\texemple/b\t0.02s': (1, 1), 'bonjour': None}.items():
            self.assertEqual(compte(x.split('\n')), n, x)


class Executions(AvecCoeur):
    def test_adresse_et_arret(self):
        projets.garde_commande(self.p, 'serveur', f'"{sys.executable}" -u -c "import time; print(chr(27) + \'[32mpret\' + chr(27) + \'[0m http://localhost:5173/\'); time.sleep(60)"')
        e = self.c.executions.lance(self.p, 'serveur')
        attends(lambda: e.adresse)
        self.assertEqual(e.adresse, 'http://localhost:5173')
        self.assertEqual(e.lignes[0], 'pret http://localhost:5173/')
        self.assertIs(self.c.executions.lance(self.p, 'serveur'), e)  # deja en marche
        self.c.executions.arrete(e.id)
        attends(lambda: e.fin)
        self.assertIn('arrêté', e.verdict)


class Claude(unittest.TestCase):
    def test_environnement(self):
        "Aucune cle API ne passe a Claude Code : seul le compte de la personne sert."
        from unittest import mock
        with mock.patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'x', 'CLAUDECODE': '1', 'CLAUDE_CODE_X': '1', 'GARDE': '1'}):
            e = claude.environnement()
        self.assertIn('GARDE', e)
        self.assertFalse([k for k in e if k.startswith(('ANTHROPIC', 'CLAUDE'))])

    def test_commande(self):
        c = claude.commande('claude', 'consignes « é »', 'sonnet', 'low', 'essai')
        self.assertEqual(c[c.index('--permission-mode') + 1], 'default')
        self.assertIn('--strict-mcp-config', c)
        R = json.loads(c[c.index('--settings') + 1])['permissions']
        self.assertIn('Read(**/.env)', R['ask'])
        self.assertTrue(any(x.startswith('Read(//') and x.endswith('/app.json*)') for x in R['deny']))
        self.assertEqual(Path(c[c.index('--append-system-prompt-file') + 1]).read_text(encoding='utf8'), 'consignes « é »')

    def test_decoupe(self):
        d = Decoupe()
        P = d.ajoute('Bonjour. Voici `total`.\n\n### Suite\na | b') + d.fin()
        self.assertEqual(P[0], 'Bonjour.')
        self.assertEqual(d.fiche(), ('Suite', [['a', 'b']]))


class Reglages(unittest.TestCase):
    def test_valeurs(self):
        for k, v in (('permission', 'x'), ('garde', 1), ('vitesse', 9), ('racines', 'x'), ('rien', 1)):
            with self.assertRaises(ValueError):
                config.change(**{k: v})

    def test_abime(self):
        config.FICHIER.write_text('{pas du json')
        self.assertEqual(config.lis('permission'), 'libre')
        config.change(vitesse=1.2)
        self.assertEqual(config.lis('vitesse'), 1.2)


if __name__ == '__main__':
    unittest.main()

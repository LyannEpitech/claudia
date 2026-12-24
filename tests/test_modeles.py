import tests  # noqa: F401
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from claudia import config, reflexes
from claudia.cerveau import claude, modeles
from tests.outils import AvecCoeur, attends
from tests.test_reflexes import C

TOUS = ['low', 'medium', 'high', 'xhigh', 'max']


def m(v, nom, efforts=TOUS):
    return modeles.fiche({'value': v, 'displayName': nom, 'description': 'Opus 5.5 · Best', **({'supportedEffortLevels': efforts} if efforts else {})})


L = [m('default', 'Default (recommended)'), m('opus', 'Opus 5.6'), m('fable', 'Fable 5.2'), m('claude-opus-4-8', 'Opus 4.8'), m('claude-opus-4-6', 'Opus 4.6', ['low', 'medium', 'high', 'max']), m('claude-haiku-4-5-20251001', 'Haiku 4.5', None)]


def avec_liste(t):
    p = mock.patch.object(modeles, 'liste', lambda: L)
    p.start()
    t.addCleanup(p.stop)
    t.addCleanup(config.change, modele='sonnet', effort='low', modele_taches='sonnet', effort_taches='medium')


class Liste(unittest.TestCase):
    def test_fiches(self):
        self.assertEqual((L[0]['nom'], L[0]['ancien'], L[3]['ancien'], L[5]['efforts']), ('Opus 5.5', False, True, []))

    def test_lue_chez_claude_code(self):
        r = {'type': 'control_response', 'response': {'response': {'models': [{'value': 'opus', 'displayName': 'Opus 5.6', 'supportedEffortLevels': TOUS}]}}}
        with mock.patch.object(modeles.subprocess, 'run', return_value=mock.Mock(stdout=json.dumps({'type': 'system'}) + '\n' + json.dumps(r))):
            self.assertEqual(modeles.demande('claude'), [{'valeur': 'opus', 'nom': 'Opus 5.6', 'efforts': TOUS, 'ancien': False}])

    def test_sans_claude_code(self):
        self.assertEqual(modeles.liste(), modeles.SECOURS)

    def test_effort(self):
        avec_liste(self)
        for v, voulu, pris in (('opus', 'max', 'max'), ('claude-opus-4-6', 'xhigh', 'high'), ('claude-opus-4-6', 'max', 'max'), ('claude-haiku-4-5-20251001', 'max', None), ('futur', 'xhigh', 'xhigh')):
            self.assertEqual(modeles.effort(v, voulu), pris, (v, voulu))
        self.assertNotIn('--effort', claude.commande('claude', 'x', 'claude-haiku-4-5-20251001', None, 'essai'))

    def test_noms_refuses(self):
        for x in ('--dangerously-skip-permissions', '', 'a b', 'x' * 100, 3):
            with self.assertRaises(ValueError):
                config.change(modele=x)
        with self.assertRaises(ValueError):
            config.change(effort='ultra')

    @unittest.skipIf(sys.platform == 'win32', 'liens symboliques')
    def test_programme_le_plus_recent(self):
        d = config.DONNEES / 'maison'
        for x in ('.local/share/claude/versions/2.1.289', '.config/Claude/claude-code/2.1.354/a1/claude', '.config/Claude/claude-code/2.1.90/b2/claude'):
            (d / x).parent.mkdir(parents=True, exist_ok=True)
            (d / x).touch(mode=0o755)
        (d / '.local/bin').mkdir()
        (d / '.local/bin/claude').symlink_to(d / '.local/share/claude/versions/2.1.289')
        with mock.patch.dict(os.environ, {'HOME': str(d), 'PATH': str(d / '.local/bin')}):
            for k in ('CLAUDIA_CLAUDE', 'XDG_CONFIG_HOME'):
                os.environ.pop(k, None)
            self.assertEqual(Path(claude.programme()), d / '.config/Claude/claude-code/2.1.354/a1/claude')


class ALaVoix(unittest.TestCase):
    def setUp(self):
        avec_liste(self)
        self.c = C()

    def test_modele(self):
        for t, v in (('Passe sur Opus.', 'opus'), ('utilise le modèle Opus 4.8', 'claude-opus-4-8'), ('passe à Fable cinq point deux', 'fable'), ('switch to opus', 'opus'), ('mets-toi sur haiku 4,5', 'claude-haiku-4-5-20251001')):
            self.assertTrue(reflexes.reflexe(t, self.c), t)
            self.assertEqual(config.lis('modele'), v, t)
        self.assertIn('Opus 5.6', reflexes.reflexe('Utilise Opus pour les tâches de fond', self.c))
        self.assertEqual(config.lis('modele_taches'), 'opus')
        self.assertIn("pas trouvé", reflexes.reflexe('passe sur opus 9', self.c))

    def test_effort(self):
        config.change(modele='opus')
        for t, v in (("Mets l'effort au maximum", 'max'), ('passe en effort très élevé', 'xhigh'), ('effort court', 'low'), ('max effort', 'max'), ('set effort to medium', 'medium')):
            self.assertTrue(reflexes.reflexe(t, self.c), t)
            self.assertEqual(config.lis('effort'), v, t)
        self.assertEqual(reflexes.reflexe('Quel modèle utilises-tu ?', self.c), "J'utilise Opus 5.6. Effort moyen.")

    def test_pas_un_ordre(self):
        for t in ("utilise opus pour coder l'audio du site", 'fais un effort sur les tests'):
            self.assertIsNone(reflexes.reflexe(t, self.c), t)


class Conversation(AvecCoeur):
    def test_longue_reflexion(self):
        with mock.patch('claudia.cerveau.ligne.PATIENCE', .2):
            self.c.entend('pense longtemps')
            attends(lambda: any('Voilà' in x for x in self.dits))
        self.assertEqual(self.dits[0], 'Je réfléchis.')
        self.assertEqual(self.dits.count('Je réfléchis.'), 1)

    def test_modele_indisponible(self):
        self.c.entend('modele absent')
        attends(lambda: any('modèle choisi' in x for x in self.dits))
        self.repos()
        config.change(modele='opus')  # un autre modele : nouvel essai immediat
        self.c.entend('bonjour')
        attends(lambda: any('Voilà' in x for x in self.dits), 2)


if __name__ == '__main__':
    unittest.main()

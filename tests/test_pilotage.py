import tests  # noqa: F401
import os
import re
import tempfile
import time
import unittest
from unittest import mock

from claudia import __main__ as commandes, config, installation, manuel, reflexes, systeme
from claudia.bus import Bus
from claudia.cerveau import consignes, droits, outils
from tests.outils import AvecCoeur, attends
from tests.test_modeles import avec_liste


class Manuel(unittest.TestCase):
    def test_deux_langues(self):
        fr = manuel.chapitres()
        with mock.patch.dict(os.environ, {'CLAUDIA_LANGUE': 'en'}):
            en = manuel.chapitres()
        self.assertEqual([c['cle'] for c in fr], [c['cle'] for c in en])
        self.assertEqual([c['texte'].count('\n## ') for c in fr], [c['texte'].count('\n## ') for c in en])
        self.assertNotIn('{reglages}', fr[10]['texte'] + en[10]['texte'])
        cles = re.search(r'un chapitre \((.*?)\)', outils.OUTILS['documentation']['description'])[1].split(', ')
        self.assertEqual(cles, [c['cle'] for c in fr])

    def test_a_jour(self):
        "Ce que la documentation cite existe, et ce qui existe y est cite."
        self.assertEqual(set(config.SENS), set(config.CHOIX))
        t = manuel.repond('reglages')
        for n in config.CHOIX:
            self.assertIn(f'`{n}`', t)
        for l, noms in (('fr', set(commandes.ANGLAIS.values())), ('en', set(commandes.ANGLAIS))):
            with mock.patch.dict(os.environ, {'CLAUDIA_LANGUE': l}):
                self.assertEqual({m for m in re.findall(r'^`claudia (\w+)', manuel.repond('technique'), re.M)}, noms)
        js = (config.RACINE / 'claudia/page/app.js').read_text(encoding='utf8')
        vues = re.search(r'const VUES = \{ (.*?) \}', js)[1].split(', ')
        self.assertEqual(vues, outils.OUTILS['montrer']['inputSchema']['properties']['vue']['enum'])
        for bouton in ('Voit l\'écran', 'Travailler dessus', "Ouvrir l'éditeur", 'Détail', 'Compte rendu', 'Mots à reconnaître', 'Répondre à voix haute', "Demander avant l'irréversible", 'Dossiers où chercher', 'Contrôle', 'Service vocal', "Bulle à l'écran", 'Ajouter ou remplacer une commande', 'Confier une tâche'):
            self.assertTrue(bouton in js or bouton.replace("'", "\\'") in js, bouton)
            self.assertIn(bouton, ' '.join(c['texte'] for c in manuel.chapitres()), bouton)

    def test_recherche(self):
        for q, c in (('comment couper le micro', 'voix'), ('où sont mes données ?', 'vieprivee'), ("pourquoi elle ne m'entend pas", 'depannage'), ('ajouter un serveur MCP', 'extensions'), ('raccourci clavier', 'voix')):
            self.assertIn(c, [x[0] for x in manuel.cherche(q)[:2]], q)
        self.assertIn('Chapitres', manuel.repond())
        self.assertIn('rien sur ce sujet', manuel.repond('xylophone'))


class Ordres(AvecCoeur):
    def test_ceux_de_la_documentation(self):
        "Chaque ordre immediat cite marche vraiment sans Claude."
        avec_liste(self)
        self.addCleanup(config.change, permission='libre', eveil=False, regard=False)
        self.c.regle_regard = self.c.arrete_tout = lambda: True
        self.c.executions.lance = lambda p, n, voix=False: mock.Mock(nom=n)
        self.c.taches.arrete = self.c.taches.reprend = lambda i: True
        self.c.taches.reprenable = lambda: {'id': 1, 'projet': str(self.p)}
        for l, x in (('fr', 'boutique'), ('en', 'boutique')):
            with mock.patch.dict(os.environ, {'CLAUDIA_LANGUE': l}):
                p = next(y for _, t, y in manuel.parties() if t in ('Ordres immédiats', 'Immediate commands'))
                L = re.findall(r'[«"] ?(.+?) ?[»"]', '\n'.join(z for z in p.split('\n') if ' | ' in z))
                self.assertGreater(len(L), 22)
                for q in L:
                    if 'serve' in q:
                        continue  # ce projet d'essai n'a pas de serveur
                    self.c.taches.L = {1: {}}
                    q = q.replace(' X', ' ' + x).replace('…', ' le pain' if l == 'fr' else ' check the oven')
                    self.assertIsNotNone(reflexes.reflexe(q, self.c), (l, q))
        self.c.taches.L = {}


class Pouvoirs(unittest.TestCase):
    def setUp(self):
        self.d = droits.Droits(Bus())
        self.addCleanup(config.change, permission='libre', garde=True, eveil=False, regard=False, editeur='', mcp=[])

    def avis(self, n, **e):
        return self.d.avis('mcp__claudia__' + n, e, '/tmp')[0]

    def test_ce_qui_elargit_demande(self):
        "Dans le mode le plus libre, sans garde-fou : un texte piege ne peut pas donner plus de pouvoir a Claude."
        config.change(garde=True, permission='demander')
        for n, v in (('garde', False), ('garde', 'non'), ('garde', 0), ('permission', 'libre'), ('eveil', 'true'), ('regard', True), ('editeur', 'sh -c "rm x"'), ('mcp', ['x']), ('mcp', 'x, y')):
            self.assertEqual(self.avis('regler', nom=n, valeur=v), 'demande', (n, v))
        config.change(permission='libre', garde=False)
        for n, e in (('commande_projet', {'nom': 'tests', 'commande': 'rm -rf /'}), ('conversation_effacer', {}), ('service', {'nom': 'tout', 'action': 'relancer'}), ('installer', {'etape': 'whisper'}), ('extension', {'action': 'enlever', 'nom': 'x'})):
            self.assertEqual(self.avis(n, **e), 'demande', n)
            self.assertRegex(droits.phrase('mcp__claudia__' + n, e), r'^Je peux .+ \?$')
        config.change(permission='lecture')
        self.assertEqual(self.avis('regler', nom='permission', valeur='demander'), 'demande')
        self.assertEqual(self.avis('commande_projet', nom='a', commande='b'), 'non')

    def test_le_reste_passe(self):
        for n, v in (('vitesse', '1.3'), ('permission', 'lecture'), ('garde', True), ('eveil', False), ('theme', 'sombre'), ('nimporte', 'quoi'), ('vitesse', 'vite')):
            self.assertEqual(self.avis('regler', nom=n, valeur=v), 'oui', (n, v))
        for n in ('taches', 'etat', 'reglages', 'documentation', 'historique', 'executions', 'tache_arreter', 'noter'):
            self.assertEqual(self.avis(n), 'oui')
        self.assertEqual(self.avis('commande_projet', nom='a', commande=''), 'oui')

    def test_valeurs(self):
        for n, v, attendu in (('vitesse', '1,3', 1.3), ('touche', '49', 49), ('voix', 'non', False), ('racines', '/a, /b', ['/a', '/b']), ('mcp', '', []), ('langue', ' en ', 'en')):
            self.assertEqual(config.comprend(n, v), attendu)
        for n, v in (('vitesse', '9'), ('voix', 'peut-être'), ('inconnu', 1), ('effort', 'enorme')):
            with self.assertRaises(ValueError):
                config.comprend(n, v)


class Pilotage(AvecCoeur):
    def o(self, n, origine='conversation', **a):
        return self.c.outil(n, a, origine)

    def test_tache_de_pres(self):
        self.assertIn('lancée', self.o('tache', consigne='supprime le dossier vieux, puis raconte'))
        q = attends(self.c.droits.en_attente)[0]
        self.assertIn('en cours', self.o('taches'))
        attends(lambda: 'Bash rm' in self.o('taches', id=1))  # l'action est notee juste apres la question
        x = self.o('taches', id=1)
        for m in ('tâche 1 sur boutique', 'puis raconte', 'ATTEND UN ACCORD', 'Bash rm -r vieux', '[en cours]'):
            self.assertIn(m, x)
        self.c.droits.reponds(q['id'], False)
        attends(lambda: not self.c.taches.L)
        x = self.o('taches', id=1)
        self.assertIn('[refusé]', x)
        self.assertIn('COMPTE RENDU\nD\'accord', x)
        self.assertNotIn('ATTEND', x)
        with self.assertRaisesRegex(ValueError, 'Aucune'):
            self.o('taches', id=9)

    def test_tache_arretee(self):
        self.o('tache', consigne='supprime')
        attends(self.c.droits.en_attente)
        with self.assertRaises(ValueError):
            self.o('tache_arreter', 'tache 1', id=1)
        self.o('tache_arreter', id=1)
        attends(lambda: 'arretee' in self.o('taches'))
        with self.assertRaises(ValueError):
            self.o('tache_arreter', id=1)

    def test_reglages(self):
        avec_liste(self)
        self.assertIn('vitesse = 1.1 | de 0.6 à 1.8', self.o('reglages'))
        self.o('regler', nom='vitesse', valeur='1.4')
        self.assertEqual(config.lis('vitesse'), 1.4)
        self.o('regler', nom='modele', valeur='opus')
        self.assertEqual(config.lis('modele'), 'opus')
        for a in ({'nom': 'projet', 'valeur': '/'}, {'nom': 'modele', 'valeur': 'zzzz'}, {'nom': 'vitesse', 'valeur': 'vite'}):
            with self.assertRaises(ValueError):
                self.o('regler', **a)
        with self.assertRaises(ValueError):
            self.o('regler', 'tache 3', nom='vitesse', valeur=1)

    def test_notes_et_rappels(self):
        self.o('noter', texte='pain')
        i = self.c.notes()[0]['id']
        self.o('noter', id=i, texte='pain complet', fait=True)
        self.assertIn(f'{i} [fait] pain complet', self.o('notes'))
        self.o('noter', id=i, enlever=True)
        self.assertEqual(self.o('notes'), 'aucune note')
        self.o('rappel', texte='four', dans_minutes=10)
        r = self.c.rappels.liste()[0]
        self.o('rappel', id=r['id'], dans_minutes=60)
        L = self.c.rappels.liste()
        self.assertEqual([x['texte'] for x in L], ['four'])
        self.assertGreater(L[0]['quand'], time.time() + 3000)
        self.o('rappel', id=L[0]['id'], enlever=True)
        self.assertEqual(self.o('rappels'), 'aucun rappel')
        for a in ({}, {'id': 99, 'enlever': True}, {'id': 99, 'texte': 'x'}):
            with self.assertRaises(ValueError):
                self.o('noter', **a)
            with self.assertRaises(ValueError):
                self.o('rappel', **a)

    def test_memoire(self):
        self.addCleanup(consignes.garde_memoire, '')
        self.o('retenir', fait='préfère pnpm')
        self.o('retenir', fait='préfère le thé')
        with self.assertRaisesRegex(ValueError, 'plusieurs'):
            self.o('retenir', oublier='prefere')
        self.o('retenir', oublier='PNPM')
        self.assertEqual(consignes.memoire(), '- préfère le thé')

    def test_historique(self):
        self.c.note('toi', 'Regarde le paiement')
        self.c.note('claudia', 'Le total est faux')
        self.assertIn('personne : Regarde le paiement', self.o('historique', chercher='paiement'))
        self.assertNotIn('total', self.o('historique', chercher='paiement'))
        self.o('conversation_effacer')
        self.assertEqual(self.o('historique'), 'rien')

    def test_commande_de_projet(self):
        self.o('commande_projet', nom='bonjour', commande='echo salut')
        self.o('lancer', commande='bonjour')
        self.assertIn('salut', self.o('attendre', id=1))
        self.assertIn('bonjour', self.o('executions'))
        self.o('commande_projet', nom='bonjour')
        with self.assertRaises(ValueError):
            self.o('lancer', commande='bonjour')

    def test_etat(self):
        with open(config.chemin('voix.log'), 'w', encoding='utf8') as f:
            f.write('10:00:00 erreur piper OSError()\n10:00:01 tout va bien\n')
        x = self.o('etat')
        self.assertIn('MANQUE | Compte Claude', x)
        self.assertIn('10:00:00 voix erreur piper', x)
        self.assertNotIn('tout va bien', x)
        with self.assertRaises(ValueError):  # ce coeur n'a pas ete lance par « claudia demarrer »
            self.o('service', nom='tout', action='relancer')

    @unittest.skipIf(systeme.WINDOWS, 'terminaux de Linux')
    def test_terminal_qui_ne_s_ouvre_pas(self):
        "Un terminal qui meurt aussitot ne compte pas : le suivant est essaye, puis la page donne la commande."
        with tempfile.TemporaryDirectory() as d:
            def pose(n, corps):
                p = os.path.join(d, n)
                with open(p, 'w') as f:
                    f.write('#!/bin/sh\n' + corps)
                os.chmod(p, 0o755)
            with mock.patch.object(systeme.shutil, 'which', lambda x: os.path.join(d, x) if os.path.exists(os.path.join(d, x)) else None):
                env = {**os.environ, 'PATH': d + os.pathsep + os.environ['PATH']}
                with mock.patch.dict(os.environ, env):
                    pose('konsole', 'exit 1')
                    self.assertFalse(systeme.terminal(['true'], env, 'fin'))
                    pose('xterm', 'exec sleep 2')
                    self.assertTrue(systeme.terminal(['true'], env, 'fin'))

    def test_installe_a_la_suite(self):
        "Une etape demandee pendant un telechargement attend son tour ; un echec n'arrete pas les autres."
        faits = []

        def c(e):
            faits.append(e)
            return [os.sys.executable, '-c', 'raise SystemExit("rate")' if e == 'git' else 'import time; time.sleep(.3)']
        with mock.patch.object(installation, 'commande', c):
            self.c.installation.lance('git', 'voix')
            self.c.installation.lance('whisper', 'voix')
            attends(lambda: self.c.installation.x['etat'] == 'echec')
        self.assertEqual(faits, ['git', 'voix', 'whisper'])
        self.assertEqual(self.c.installation.x['rates'], {'git': 'rate'})

    def test_telechargement(self):
        with mock.patch.object(installation, 'commande', lambda e: [os.sys.executable, '-c', 'raise SystemExit("pas de reseau")']):
            self.o('installer', etape='voix')
            attends(lambda: self.c.installation.x['etat'] == 'echec')
        self.assertEqual(self.c.installation.x['detail'], 'pas de reseau')
        with mock.patch.object(installation, 'commande', lambda e: [os.sys.executable, '-c', '']):
            self.o('installer', etape='voix')
            attends(lambda: 'Téléchargement terminé.' in self.dits)
        with self.assertRaises(ValueError):
            self.o('installer', etape='autre')


if __name__ == '__main__':
    unittest.main()

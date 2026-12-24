import tests  # noqa: F401
import time
import threading
import unittest

from claudia import config
from claudia.cerveau import consignes
from tests.outils import AvecCoeur, attends


class Conversation(AvecCoeur):
    def test_reponse(self):
        self.c.entend('explique ce projet')
        attends(lambda: 'Voilà la réponse.' in self.dits)
        self.repos()
        self.assertEqual(self.c.fiche_['titre'], 'Détails')
        self.assertIn('code | 42', self.dernier()['texte'])
        self.assertNotIn('42', ' '.join(self.dits))  # affiche, pas dit

    def test_contexte(self):
        self.c.entend('contexte', 'ECRIT')
        self.repos()
        attends(lambda: self.dernier()['qui'] == 'claudia')
        self.assertIn('PROJET boutique ; branche main', self.dernier()['texte'])
        self.assertTrue(self.dernier()['texte'].startswith('ÉCRIT: contexte'))

    def test_image(self):
        self.c.entend('regarde cette image', 'ECRIT', [('image/png', 'AAAA')])
        attends(lambda: 'Je vois 1 image.' in self.dits)

    def test_accord_a_la_voix(self):
        for rep, fin in (('Oui, vas-y.', "C'est supprimé."), ('Non.', "D'accord, je ne touche à rien.")):
            self.c.entend('supprime le dossier vieux')
            attends(self.c.droits.en_attente)
            self.assertTrue(any(x.startswith('Je peux supprimer des fichiers ? ') for x in self.dits), self.dits)
            self.c.entend(rep)
            attends(lambda: fin in self.dits)
            self.repos()
        A = self.c.activite()
        self.assertEqual([(a['decision'], a['ok']) for a in A], [('refus', 0), ('accord', 1)])

    def test_lecture_seule(self):
        config.change(permission='lecture')
        self.c.entend('modifie le fichier')
        attends(lambda: any('Refusé' in d for d in self.dits))
        attends(lambda: not self.c.droits.en_attente())

    def test_interruption_pile_au_meme_instant(self):
        "La permission est deja montree, mais la session ne l'a pas encore notee."
        s = attends(lambda: self.c.ligne.s)
        vrai, entre = s.demande_droit, threading.Event()

        def lent(*a):
            i = vrai(*a)
            entre.set()
            time.sleep(.3)
            return i
        s.demande_droit = lent
        self.c.entend('supprime le dossier vieux')
        self.assertTrue(entre.wait(5))
        self.c.ligne.tais_toi()
        attends(lambda: not self.c.droits.en_attente())

    def test_interruption(self):
        "Une nouvelle phrase coupe la precedente ; une permission en attente tombe."
        self.c.entend('supprime le dossier vieux')
        attends(self.c.droits.en_attente)
        self.c.entend('explique plutôt ce projet')
        attends(lambda: 'Voilà la réponse.' in self.dits)
        attends(lambda: not self.c.droits.en_attente())
        self.repos()
        self.c.entend('parle lentement')
        attends(lambda: 'Je commence.' in self.dits)
        self.c.entend('stop')
        self.repos()
        self.assertNotIn('Je termine.', self.dits)

    def test_panne_puis_reprise(self):
        self.c.entend('meurs')
        attends(lambda: any('joindre Claude' in d for d in self.dits))
        self.assertEqual(self.c.ligne.raison, 'panne')
        self.c.ligne.prochain = 0
        self.c.entend('explique')
        attends(lambda: 'Voilà la réponse.' in self.dits)
        self.repos()
        self.assertIsNone(self.c.ligne.raison)
        self.repos()
        self.c.entend('limite')
        attends(lambda: any("limite d'usage" in d for d in self.dits))
        self.c.entend('Quelle heure est-il ?')  # sans Claude, le reste marche
        self.assertTrue(self.dits[-1].startswith('Il est'))

    def test_changement_de_projet(self):
        s = attends(lambda: self.c.ligne.s)
        self.c.projet(self.p.parent)
        attends(lambda: self.c.ligne.s not in (None, s))
        self.assertFalse(s.vivante())

    def test_memoire(self):
        self.addCleanup(consignes.garde_memoire, '')
        with self.assertRaises(ValueError):
            self.c.outil('retenir', {'fait': 'ma clé est ghp_abcdefghijklmnop'})
        self.c.outil('retenir', {'fait': 'préfère les réponses courtes'})
        self.assertIn('préfère les réponses courtes', consignes.consignes())


class Travaux(AvecCoeur):
    def test_tests_du_projet(self):
        self.c.entend('Lance les tests')
        attends(lambda: 'boutique : 1 test en échec sur 2.' in self.dits)
        e = self.c.executions.derniere(self.p)
        self.assertEqual(e.code, 1)
        self.assertIn('FAILED', '\n'.join(self.c.executions.sortie(e.id)['lignes']))

    def test_outils(self):
        i = self.c.outil('lancer', {'commande': 'tests'}).split()[1]
        self.assertIn('1 test en échec sur 2', self.c.outil('attendre', {'id': int(i)}))
        self.assertIn('boutique', self.c.outil('projets', {}))
        self.assertIn('"branche": "main"', self.c.outil('projet_etat', {}))
        self.c.outil('rappel', {'texte': 'pause', 'dans_minutes': 5})
        self.assertIn('pause', self.c.outil('rappels', {}))
        with self.assertRaises(ValueError):
            self.c.outil('rappel', {'texte': 'x', 'a': '2020-01-01 10:00'})
        for nom, a in (('projet_changer', {'nom': 'boutique'}), ('tache', {'consigne': 'x'})):
            with self.assertRaises(ValueError):
                self.c.outil(nom, a, 'tache 1')

    def test_tache(self):
        i = self.c.taches.lance('explique tout', self.p)
        with self.assertRaises(ValueError):
            self.c.taches.lance('autre', self.p)
        attends(lambda: any(d.startswith('Tâche finie sur boutique.') for d in self.dits))
        self.assertEqual(self.c.liste_taches()[0]['etat'], 'finie')
        i = self.c.taches.lance('supprime le dossier', self.p)
        attends(lambda: self.c.droits.en_attente(f'tache {i}'))
        self.assertFalse(self.c.droits.en_attente('conversation'))
        self.c.taches.arrete(i)
        attends(lambda: self.c.liste_taches()[0]['etat'] == 'arretee')
        attends(lambda: not self.c.droits.en_attente())

    def test_rappel_sonne(self):
        self.c.rappels.ajoute(time.time() + .2, 'sortir')
        attends(lambda: 'Rappel : sortir' in self.dits)
        self.assertFalse(self.c.rappels.liste())


if __name__ == '__main__':
    unittest.main()

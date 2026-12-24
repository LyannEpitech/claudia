"""Une tache de fond vit sans le coeur, se retrouve, et reprend apres une coupure."""
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from tests.outils import FAUX, AvecCoeur, attends
from claudia import config, reflexes, systeme, taches
from claudia.base import Base
from claudia.cerveau import claude
from claudia.coeur import Coeur


class Reprise(AvecCoeur):
    def etat(self, i=1):
        return self.c.base.lis('select * from taches where id=?', i)[0]

    def coupe(self, consigne='raconte sans fin'):
        i = self.c.taches.lance(consigne, self.p)
        attends(lambda: self.etat(i)['dit'])
        self.c.taches.arrete(i)
        attends(lambda: self.etat(i)['fin'] and not self.c.taches.L)
        return i

    def test_reprend_avec_sa_memoire(self):
        i = self.coupe()
        s = self.etat()['session']
        self.assertIn('reprise', self.c.outil('tache_reprendre', {'id': i, 'precision': 'en anglais'}))
        attends(lambda: self.etat()['etat'] == 'finie')
        x = self.etat()
        self.assertEqual(x['session'], s)
        self.assertIn('Reprise avec mémoire', x['resultat'])
        self.assertIn('en anglais', x['resultat'])
        self.assertNotIn('raconte sans fin', x['resultat'])
        attends(lambda: not self.c.taches.L)
        for faux in (i, 99):
            with self.assertRaises(ValueError):
                self.c.taches.reprend(faux)
        with self.assertRaises(ValueError):
            self.c.outil('tache_reprendre', {'id': i}, 'tache 1')

    def test_reprend_sans_memoire(self):
        "Claude Code a oublie la session : la tache repart de la consigne et de ce qu'elle a deja fait."
        i = self.coupe()
        self.c.base.ajoute('activite', t=time.time(), origine=f'tache {i}', projet=str(self.p), outil='Edit', resume='paiement.py', decision='auto', ok=1)
        vrai = self.c.taches.ouvre

        def ouvre(x, reprise, *a):
            return claude.Session(x['projet'], [sys.executable, FAUX, '--resume', 'oublie'], *(a[0], a[2], a[1])) if reprise else vrai(x, reprise, *a)
        self.c.taches.ouvre = ouvre
        self.c.taches.reprend(i)
        attends(lambda: self.etat()['etat'] == 'finie')
        for m in ('Reprise sans mémoire', 'raconte sans fin', 'Edit paiement.py', 'Je commence.'):
            self.assertIn(m, self.etat()['resultat'])

    def test_a_la_voix(self):
        self.assertIsNone(reflexes.reflexe('reprends la tâche', self.c))
        i = self.coupe()
        self.c.entend('Reprends la tâche.', 'PAGE')
        attends(lambda: self.etat(i)['etat'] == 'finie')
        self.assertTrue(any('Je reprends la tâche sur boutique' in d for d in self.dits))

    def test_duree_sans_la_pause(self):
        self.assertEqual(taches.duree({'t': 0, 'depart': 1000, 'fin': 1010, 'avant': 5}), 15)
        self.assertEqual(taches.duree({'t': 1000, 'depart': None, 'fin': 1010, 'avant': None}), 10)


class Separee(AvecCoeur):
    "Le vrai programme de tache, avec le faux Claude."

    def setUp(self):
        super().setUp()
        f = self.p.parent / ('claude.cmd' if systeme.WINDOWS else 'claude')
        f.write_text(f'@"{sys.executable}" "{FAUX}"\r\n' if systeme.WINDOWS else f'#!/bin/sh\ncase "$*" in *--resume*) r=--resume;; esac\nexec "{sys.executable}" "{FAUX}" $r\n')
        f.chmod(0o755)
        for p in (mock.patch.dict(os.environ, {'CLAUDIA_CLAUDE': str(f), 'CLAUDIA_MUET': '1'}),):
            p.start()
            self.addCleanup(p.stop)
        self.fichier = str(self.p.parent / 'taches.db')
        self.addCleanup(self.nettoie)
        self.coeurs = []

    def nettoie(self):
        b = Base(self.fichier, coeur=False)
        for x in b.lis('select pid from taches where pid is not null'):
            if systeme.vivant(x['pid'], 'claudia.travail'):
                systeme.tue(x['pid'])
        b.ferme()

    def coeur(self):
        c = Coeur(self.fichier, lambda d: self.session(d, 'conversation'))
        c.regard.sans_question = lambda: False
        c.notifie = lambda *a: None
        c.paroles = []
        c.dire = lambda x, **k: c.paroles.append(x)
        c.bus.presents = lambda r: True
        self.addCleanup(c.taches.ferme)
        c.taches.demarre()
        return c

    def lis(self, c, i=1):
        return c.base.lis('select * from taches where id=?', i)[0]

    def test_continue_sans_le_coeur(self):
        "Le coeur s'arrete, la tache pose sa question dans le vide, un autre coeur la retrouve et y repond."
        c = self.coeur()
        i = c.taches.lance('supprime le dossier', self.p)
        attends(c.droits.en_attente, 40)
        pid = self.lis(c)['pid']
        self.assertNotIn(pid, systeme._descendants(os.getpid()) if not systeme.WINDOWS else [])
        c.taches.ferme()
        time.sleep(1)
        self.assertTrue(systeme.vivant(pid, 'claudia.travail'))
        d = self.coeur()
        self.assertIn(i, d.taches.L)
        q = attends(d.droits.en_attente, 20)[0]
        self.assertEqual(q['origine'], f'tache {i}')
        d.droits.reponds(q['id'], True)
        attends(lambda: self.lis(d)['etat'] == 'finie', 30)
        attends(lambda: any('Tâche finie' in x for x in d.paroles))
        self.assertIn("C'est supprimé", self.lis(d)['resultat'])

    def test_finie_en_son_absence(self):
        c = self.coeur()
        c.taches.lance('raconte lentement', self.p)
        c.taches.ferme()
        attends(lambda: self.lis(c)['fin'], 40)
        time.sleep(.5)
        if not self.lis(c)['dite']:
            d = self.coeur()
            attends(lambda: any('Tâche finie' in x for x in d.paroles))
        e = self.coeur()
        time.sleep(.8)
        self.assertEqual(e.paroles, [])  # dite une seule fois

    def test_tuee_puis_reprise(self):
        "Le programme disparait d'un coup : marquee interrompue, puis reprise."
        c = self.coeur()
        i = c.taches.lance('raconte sans fin', self.p)
        attends(lambda: self.lis(c)['dit'], 40)
        systeme.tue(self.lis(c)['pid']) if systeme.WINDOWS else os.kill(self.lis(c)['pid'], 9)
        attends(lambda: self.lis(c)['etat'] == 'interrompue', 20)
        attends(lambda: any('coupée' in x for x in c.paroles))
        attends(lambda: not c.taches.L)
        c.taches.reprend(i)
        attends(lambda: self.lis(c)['etat'] == 'finie', 40)
        self.assertIn('Reprise', self.lis(c)['resultat'])

    def test_arretee_puis_coupe_tout(self):
        c = self.coeur()
        i = c.taches.lance('raconte sans fin', self.p)
        attends(lambda: self.lis(c)['dit'], 40)
        pid = self.lis(c)['pid']
        self.assertTrue(c.taches.arrete(i))
        attends(lambda: self.lis(c)['etat'] == 'arretee', 20)
        attends(lambda: not systeme.vivant(pid, 'claudia.travail'))
        attends(lambda: not c.taches.L)
        c.taches.lance('raconte sans fin', self.p)
        attends(lambda: self.lis(c, 2)['dit'], 40)
        with mock.patch.object(config, 'chemin', lambda n: self.fichier if n == 'claudia.db' else str(config.DONNEES / n)):
            self.assertEqual(taches.coupe_tout(), 1)
        self.assertEqual(self.lis(c, 2)['etat'], 'interrompue')


class AncienneBase(unittest.TestCase):
    def test_colonnes_ajoutees(self):
        "Une base de la version 0.1.0 s'ouvre, et ses taches se reprennent."
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            s = sqlite3.connect(d + '/a.db')
            s.execute('create table taches(id integer primary key, t real, fin real, projet text, consigne text, etat text, resultat text)')
            s.execute("insert into taches values(1,1,2,'/x','c','arretee','')")
            s.commit()
            s.close()
            for _ in range(2):
                b = Base(d + '/a.db')
                x = b.lis('select * from taches')[0]
                self.assertEqual((x['stop'], x['dite'], x['session']), (0, 1, None))
                b.ferme()


class Commande(unittest.TestCase):
    def test_session_gardee_pour_les_taches_seules(self):
        for s, r, attendu, absent in ((None, False, '--no-session-persistence', '--session-id'), ('u', False, '--session-id', '--resume'), ('u', True, '--resume', '--session-id')):
            L = claude.commande('claude', 'x', 'opus', None, 'tache 1', s, r)
            self.assertIn(attendu, L)
            self.assertNotIn(absent, L)
        self.assertEqual(subprocess.run([sys.executable, '-m', 'claudia', 'etat'], cwd=config.RACINE, capture_output=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()

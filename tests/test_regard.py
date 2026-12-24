import tests  # noqa: F401
import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from claudia import config, projets, regard, systeme
from tests.outils import AvecCoeur, attends

FAUX_OEIL = '''import json, sys
r = json.loads(sys.stdin.readline())
print(json.dumps(%s), flush=True)
for l in sys.stdin:
    d = json.loads(l)
    if d['quoi'] == 'image':
        z = d['zone'] or [0, 0, 1, 1]
        print(json.dumps({'id': d['id'], 'r': {'b64': 'QUJD', 'l': 1000, 'h': 500, 'zone': z, 'age': 0}}), flush=True)
    else:
        print(json.dumps({'id': d['id'], 'erreur': 'non'}), flush=True)
'''


class Phrases(unittest.TestCase):
    def test_parle_de_l_ecran(self):
        for x in ("Regarde mon écran.", 'Entoure le bouton', 'Où est le menu des réglages ?', 'où est-ce que je clique ?', "qu'est-ce que c'est que cette fenêtre", 'Tu vois ce message ?', 'show me where the button is', "Qu'est-ce qui vient de se passer ?", 'Montre-moi comment faire'):
            self.assertTrue(regard.PARLE_ECRAN.search(projets.plat(x)), x)
        for x in ('Lance les tests.', 'Corrige la fonction total', 'Quel temps fait-il demain ?', 'Explique ce fichier', 'Rappelle-moi dans dix minutes'):
            self.assertFalse(regard.PARLE_ECRAN.search(projets.plat(x)), x)


class Regard(AvecCoeur):
    def setUp(self):
        super().setUp()
        self.r = self.c.regard
        self.L = []
        self.r._demande = self.demande
        self.vu = [bytes(432)]

    def demande(self, quoi, **k):
        self.L.append((quoi, k))
        if quoi == 'image':
            return {'b64': 'QUJD', 'l': 1920, 'h': 1200, 'zone': k['zone'] or [0, 0, 1, 1]}
        if quoi == 'empreinte':
            return {'L': [base64.b64encode(self.vu[0]).decode() for _ in k['zones']]}
        return {'L': [{'il_y_a': 2.0, 'b64': 'QUJD', 'l': 10, 'h': 10}]}

    def dessins(self):
        q = self.c.bus.abonne('bulle')
        self.addCleanup(self.c.bus.quitte, q)

        def suivant():
            while True:
                g, x = q.get(timeout=5)
                if g == 'dessin':
                    return json.loads(x)
        return suivant

    def test_coordonnees(self):
        "Une vue agrandie rend des coordonnees justes sur l'ecran entier."
        self.c.o_voir_ecran('conversation')
        self.assertEqual(self.r.fraction(1, [0, 0, 960, 600]), [0, 0, .5, .5])
        self.c.o_voir_ecran('conversation', vue=1, zone=[960, 600, 1920, 1200])
        self.assertEqual(self.r.fraction(None, [960, 600, 1920, 1200]), [.75, .75, 1, 1])
        self.assertEqual(self.r.fraction(1, [-5, 0, 5000, 1200]), [0, 0, 1, 1])
        for v, z in ((99, [0, 0, 1, 1]), (1, [0, 0, 1]), (1, ['a', 0, 1, 1]), (1, [0, 0, float('nan'), 1])):
            with self.assertRaises(ValueError):
                self.r.fraction(v, z)

    def test_taille_pour_claude(self):
        for m, (cote, carres) in (('opus', (1920, 4784)), ('claude-opus-4-6', (1568, 1568))):
            self.assertEqual(regard.limites(m), (cote, carres))
            l, h = regard.taille(3840, 2400, cote, carres)
            self.assertLessEqual(-(-l // 28) * -(-h // 28), carres)
            self.assertAlmostEqual(l / h, 1.6, 2)

    def test_dessin(self):
        self.r.voit('sonnet')
        with self.assertRaises(ValueError):  # personne pour dessiner
            self.r.dessine([{'forme': 'cercle', 'zone': [0, 0, 10, 10]}])
        suivant = self.dessins()
        self.c.o_annoter('conversation', [{'forme': 'fleche', 'zone': [960, 600, 192, 120], 'texte': 'Ici'}])
        d = suivant()
        self.assertEqual(d['formes'], [{'forme': 'fleche', 'zone': [.1, .1, .5, .5], 'texte': 'Ici', 'couleur': 'bleu'}])
        for f in ([], [{'forme': 'etoile', 'zone': [0, 0, 1, 1]}], [{'forme': 'cercle'}], [{'forme': 'cercle', 'zone': [0, 0, 1, 1], 'couleur': 'violet'}]):
            with self.assertRaises(ValueError):
                self.r.dessine(f)

    def test_s_efface_si_la_page_change(self):
        suivant = self.dessins()
        self.r.voit('sonnet')
        self.r.ouvert = lambda: True
        self.r.dessine([{'forme': 'cercle', 'zone': [0, 0, 100, 100]}])
        self.assertTrue(suivant()['formes'])
        attends(lambda: sum(q == 'empreinte' for q, _ in self.L) >= 2)
        self.vu[0] = b'\xc0' * 432
        self.assertEqual(suivant()['formes'], [])

    def test_image_jointe_a_la_question(self):
        self.r.sans_question = lambda: True
        self.c.entend('image : tu vois quoi sur mon écran ?')
        attends(lambda: any('Je vois 1 image' in x for x in self.dits))
        self.repos()
        self.L.clear()
        self.c.entend('bonjour')
        attends(lambda: any('Voilà' in x for x in self.dits))
        self.assertEqual(self.L, [])

    def test_a_la_voix(self):
        suivant = self.dessins()
        self.c.entend('Efface les flèches')
        self.assertEqual(suivant()['formes'], [])
        with mock.patch.object(self.c, 'regle_regard') as f:
            self.c.entend('Surveille mon écran.')
            self.assertTrue(config.lis('regard'))
            self.c.entend('Arrête de regarder mon écran')
            self.assertFalse(config.lis('regard'))
            attends(lambda: f.call_count == 2)

    def test_memoire(self):
        self.assertEqual([x['type'] for x in self.c.o_voir_ecran('conversation', depuis=10)], ['text', 'image'])


@unittest.skipIf(systeme.WINDOWS, 'sous Windows, pas de programme a part')
class Programme(AvecCoeur):
    def oeil(self, reponse):
        f = Path(self.t.name) / 'oeil.py'
        f.write_text(FAUX_OEIL % reponse)
        r = self.c.regard
        r.commande = lambda: [sys.executable, str(f)]
        self.addCleanup(Path(regard.JETON).unlink, missing_ok=True)
        return r

    def test_ouvre_voit_ferme(self):
        r = self.oeil("{'pret': True, 'jeton': 'j1', 'place': [0, 0]}")
        self.assertIn('1000 × 500', r.voit('sonnet')[2])
        self.assertTrue(r.ouvert())
        self.assertEqual(os.stat(regard.JETON).st_mode & 0o777, 0o600)
        with self.assertRaises(OSError):
            r.passe(5)
        r.ferme()
        self.assertFalse(r.ouvert())

    def test_refus(self):
        r = self.oeil("{'erreur': 'refus'}")
        config.change(regard=True)
        self.c.regle_regard()
        self.assertFalse(config.lis('regard'))
        with self.assertRaisesRegex(OSError, 'pas été accepté'):
            r.voit('sonnet')

    def test_se_ferme_au_repos(self):
        r = self.oeil("{'pret': True}")
        with mock.patch.object(regard, 'REPOS', .1):
            r.voit('sonnet')
            attends(lambda: not r.ouvert())

    def test_sans_modules(self):
        "Le vrai programme dit ce qui manque au lieu de planter."
        r = subprocess.run([sys.executable, '-S', '-c', f"import sys, runpy; sys.modules['gi'] = None; runpy.run_path({str(Path(regard.__file__).with_name('affichage') / 'oeil_linux.py')!r})"], input='', capture_output=True, text=True, timeout=20)
        self.assertEqual(json.loads(r.stdout)['erreur'], 'absent')


class Dessins(unittest.TestCase):
    def setUp(self):
        try:
            from claudia.affichage import dessins, toile
        except OSError as x:
            self.skipTest(str(x))
        self.d, self.t = dessins, toile

    def test_tout_tient_dans_la_fenetre(self):
        F = [{'forme': f, 'zone': z, 'texte': 'Une étiquette assez longue pour prendre deux lignes entières', 'couleur': 'vert'} for f in regard.FORMES for z in ([0, 0, .02, .02], [.97, .97, 1, 1], [.4, .4, .6, .5])]
        for f in F:
            x, y, l, h = self.d.cadre([f], 1920, 1200, 1.1)
            self.assertTrue(x >= 0 and y >= 0 and x + l <= 1920 and y + h <= 1200 and l > 0 and h > 0, f)
            t = self.t.Toile(l, h)
            self.d.peint(t, [f], 1920, 1200, 1.1, x, y)
            t.ferme()

    def test_trace(self):
        "Fleches et logo : la ligne brisee laisse bien une marque, sous Linux comme sous Windows."
        with tempfile.TemporaryDirectory() as d:
            P = []
            for i in range(2):
                t = self.t.Toile(60, 60)
                if i:
                    t.trace([[(5, 5), (50, 30), (5, 55)], [(5, 30), (50, 30)]], ('5b74ff', .9), 4)
                t.png(Path(d) / f'{i}.png')
                t.ferme()
                P.append((Path(d) / f'{i}.png').read_bytes())
            self.assertGreater(len(P[1]), len(P[0]) + 100)

    def test_etiquette_ne_cache_pas_la_cible(self):
        t = self.t.Toile(10, 10)
        for z in ([.93, .93, .96, .97], [.02, .02, .05, .05], [.5, .5, .6, .55]):
            for forme in ('cercle', 'fleche', 'cadre'):
                f = {'forme': forme, 'zone': z, 'texte': 'Les réglages sont ici', 'couleur': 'bleu'}
                boites = []
                with mock.patch.object(t, 'boite', lambda x, y, l, h, *a: boites.append((x, y, l, h))), mock.patch.object(t, 'texte'):
                    self.d.peint(t, [f], 1920, 1200, 1.1)
                x, y, l, h = boites[-1]
                a, b, c, e = z[0] * 1920, z[1] * 1200, z[2] * 1920, z[3] * 1200
                self.assertFalse(x < c and a < x + l and y < e and b < y + h, (forme, z))
        t.ferme()


@unittest.skipUnless(systeme.WINDOWS, 'Windows')
class Windows(unittest.TestCase):
    def test_image(self):
        from claudia.affichage import oeil_windows as o
        x = o.image(regard.taille, [0, 0, .1, .1])
        b = base64.b64decode(x['b64'])
        self.assertEqual(b[:4], b'\x89PNG')
        self.assertEqual((int.from_bytes(b[16:20], 'big'), int.from_bytes(b[20:24], 'big')), (x['l'], x['h']))
        self.assertEqual(len(base64.b64decode(o.empreinte([[0, 0, .5, .5]])['L'][0])), 432)


if __name__ == '__main__':
    unittest.main()

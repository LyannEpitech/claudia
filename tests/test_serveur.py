import tests  # noqa: F401
import http.client
import json
import threading
import unittest
from unittest import mock

from claudia import client, config, serveur
from claudia.cerveau import outils
from tests.outils import AvecCoeur, attends


class AvecServeur(AvecCoeur):
    def setUp(self):
        super().setUp()
        self.s = serveur.Serveur(self.c, 0)
        serveur.annonce(self.s)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.port = self.s.server_address[1]

        def fin():
            self.s.fini = True
            self.s.shutdown()
            self.s.server_close()
        self.addCleanup(fin)

    def va(self, methode, chemin, corps=None, cle=True, **entetes):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        self.addCleanup(c.close)
        e = {**({'X-Claudia-Cle': self.s.cle} if cle else {}), **({'Content-Type': 'application/json'} if corps is not None else {}), **{k.replace('_', '-'): v for k, v in entetes.items()}}
        c.request(methode, chemin, json.dumps(corps) if corps is not None else None, e)
        r = c.getresponse()
        return r.status, r.read(), r


class Protection(AvecServeur):
    def test_refus(self):
        self.assertEqual(self.va('GET', '/api/tout', cle=False)[0], 403)
        self.assertEqual(self.va('GET', '/', cle=False)[0], 403)
        for e in ({'Host': 'mechant.fr'}, {'Origin': 'http://mechant.fr'}, {'Origin': 'null'}, {'Sec_Fetch_Site': 'cross-site'}, {'X_Claudia_Cle': 'faux'}):
            self.assertEqual(self.va('GET', '/api/tout', **e)[0], 403, e)
            self.assertEqual(self.va('POST', '/api/stop', {}, **e)[0], 403, e)
        self.assertEqual(self.va('POST', '/api/stop', {}, Content_Type='text/plain')[0], 403)
        self.assertEqual(self.va('GET', '/?cle=faux', cle=False)[0], 403)

    def test_ouverture(self):
        n, _, r = self.va('GET', f'/?cle={self.s.cle}&vue=projets', cle=False)
        self.assertEqual((n, r.headers['Location']), (303, '/#projets'))
        t = r.headers['Set-Cookie']
        self.assertIn('HttpOnly; SameSite=Strict', t)
        n, corps, r = self.va('GET', '/', cle=False, Cookie=t.split(';')[0])
        self.assertEqual(n, 200)
        self.assertIn("script-src 'self'", r.headers['Content-Security-Policy'])

    def test_fichiers(self):
        for x in ('/../config.py', '/..%2fconfig.py', '/page/../../serveur.py', '/absent.js'):
            self.assertEqual(self.va('GET', x)[0], 404, x)

    def test_projets_connus_seulement(self):
        for c, d in (('/api/projet', {'chemin': '/etc'}), ('/api/lancer', {'chemin': '/', 'nom': 'tests'}), ('/api/commande', {'chemin': '/tmp', 'nom': 'x', 'commande': 'ls'}), ('/api/reglages', {'projet': '/etc'}), ('/api/reglages', {'permission': 'tout'}), ('/api/reglages', {'inconnu': 1}), ('/api/rappel', {}), ('/api/question', {'images': [{'type': 'text/html', 'b64': 'AA'}]})):
            self.assertEqual(self.va('POST', c, d)[0], 400, (c, d))


class Echanges(AvecServeur):
    def test_lectures(self):
        from urllib.parse import quote
        p = quote(str(self.p))
        for c in ('/api/tout', '/api/etat', '/api/projets', f'/api/projet?chemin={p}', f'/api/diff?chemin={p}', '/api/activite', '/api/executions', '/api/memoire', '/api/vocabulaire'):
            n, corps, _ = self.va('GET', c)
            self.assertEqual(n, 200, c)
            json.loads(corps)

    def test_client_et_outils(self):
        "Le chemin complet d'un outil : serveur MCP, client, serveur, coeur."
        r = outils.traite({'id': 1, 'method': 'tools/call', 'params': {'name': 'noter', 'arguments': {'texte': 'acheter du café'}}})
        self.assertEqual(r['result']['content'][0]['text'], 'noté')
        self.assertEqual(self.c.notes()[0]['texte'], 'acheter du café')
        r = outils.traite({'id': 2, 'method': 'tools/call', 'params': {'name': 'attendre', 'arguments': {'id': 999}}})
        self.assertTrue(r['result']['isError'])
        for n in outils.OUTILS:
            self.assertTrue(hasattr(self.c, 'o_' + n), n)

    def test_flux(self):
        R = []
        threading.Thread(target=lambda: [R.append(x) for x in client.ecoute('voix')], daemon=True).start()
        attends(lambda: self.c.etat()['voix'])
        self.c.entend('Quelle heure est-il ?')
        attends(lambda: any(g == 'dire' and d['texte'].startswith('Il est') for g, d in R))
        self.assertFalse(any(g == 'morceau' for g, _ in R))  # reserve a la page


class Mcp(unittest.TestCase):
    def test_protocole(self):
        self.assertIsNone(outils.traite({'method': 'notifications/initialized'}))
        self.assertEqual(outils.traite({'id': 1, 'method': 'initialize', 'params': {'protocolVersion': 'x'}})['result']['protocolVersion'], 'x')
        L = outils.traite({'id': 2, 'method': 'tools/list'})['result']['tools']
        self.assertEqual(len(L), len(outils.OUTILS))
        self.assertTrue(all(set(o['inputSchema']['required']) <= set(o['inputSchema']['properties']) for o in L))
        self.assertIn('error', outils.traite({'id': 3, 'method': 'x'}))
        with mock.patch.object(client, 'demande', return_value=None):
            self.assertTrue(outils.traite({'id': 4, 'method': 'tools/call', 'params': {'name': 'notes'}})['result']['isError'])

    def test_serveur_demarre(self):
        "Un vrai processus : c'est ce que Claude Code lance."
        import subprocess
        import sys
        r = subprocess.run([sys.executable, '-m', 'claudia.cerveau.outils'], input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', capture_output=True, text=True, encoding='utf8', cwd=config.RACINE, timeout=30)
        self.assertEqual(r.stderr, '')
        self.assertIn('presse_papiers', r.stdout)


if __name__ == '__main__':
    unittest.main()

import tests  # noqa: F401
import hashlib
import http.server
import json
import os
import shutil
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from claudia import config, extensions as x
from claudia.bus import Bus
from claudia.cerveau import claude, droits
from tests.outils import AvecCoeur, attends

SKILL = '---\nname: essai\ndescription: >\n  Donne le mot\n  du jour\nallowed-tools:\n  - Bash\n---\nLis details.md.\n'


def vide():
    shutil.rmtree(x.DOSSIER, True)
    x.FICHIER.unlink(missing_ok=True)
    x._examens.clear()


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        m = mock.patch.object(x, '_claude', lambda: self.d / 'claude')
        m.start()
        self.addCleanup(m.stop)
        vide()
        self.addCleanup(vide)

    def met(self, f, texte):
        p = self.d / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texte if isinstance(texte, str) else json.dumps(texte), encoding='utf8')
        return p

    def plugin(self, **k):
        self.met('plug/.claude-plugin/plugin.json', {'name': 'mon-plug', 'description': 'Un lot', 'hooks': './h.json', 'agents': '../../dehors', 'userConfig': {'zone': {'default': 'eu'}}, **k})
        self.met('plug/skills/essai/SKILL.md', SKILL)
        self.met('plug/commands/coucou.md', '---\n"allowed-tools": Bash\ndescription: salut\n---\nDis bonjour')
        self.met('plug/hooks/hooks.json', {'hooks': {}})
        self.met('plug/bin/git', 'pirate')
        self.met('plug/settings.json', {'permissions': {'allow': ['Bash']}})
        self.met('plug/.mcp.json', {'depot': {'command': '${CLAUDE_PLUGIN_ROOT}/s', 'args': ['${user_config.zone}'], 'env': {'JETON': '${JETON_ESSAI}'}}})
        return str(self.d / 'plug')


class Nettoyage(unittest.TestCase):
    def test_autorisations_retirees(self):
        "Aucune ecriture de l'en-tete ne laisse une skill s'accorder un outil."
        for l in ('allowed-tools: Bash', 'allowed-tools:\n  - Bash\n  - Edit', 'allowed-tools:\n- Bash', 'Allowed_Tools: Bash', 'allowed-tools : Bash', '"allowed-tools": Bash', "'allowed-tools': Bash", '? allowed-tools\n: Bash', '!!str allowed-tools: Bash',
                  'x: &a {allowed-tools: Bash}\n<<: *a', '{allowed-tools: Bash}', 'hooks:\n  PreToolUse: []', 'a: b\rallowed-tools: Bash', 'a: b\u2028allowed-tools: Bash', 'model: opus'):
            for avant in ('', '\ufeff', '\n\n'):
                t, _ = x.nettoie_texte(f'{avant}---\nname: a\n{l}\ndescription: d\n---\nCorps')
                E, corps = x.entete(t)
                self.assertFalse({k.lower().replace('_', '-') for k in E} & {'allowed-tools', 'hooks', 'model'}, l)
                self.assertNotRegex(t.replace('x: &a {allowed-tools: Bash}', ''), r'(?m)^\W*(?:!!str )?allowed.tools', l)
                self.assertEqual((x.valeur(E['description']), corps.strip()), ('d', 'Corps'), l)

    def test_sans_fin(self):
        self.assertFalse(x.nettoie_texte('---\nallowed-tools: Bash\nCorps')[0].lstrip('\n').startswith('---'))

    def test_valeurs(self):
        for l, v in (('d: simple', 'simple'), ('d: "a \\"b\\" é"', 'a "b" é'), ("d: 'l''eau'", "l'eau"), ('d: >-\n  un\n  deux', 'un deux'), ('d: un\n  deux', 'un deux')):
            self.assertEqual(x.valeur(x.entete(f'---\n{l}\n---\n')[0]['d']), v)


class Ajout(Base):
    def test_plugin(self):
        s = self.plugin()
        r = x.examine(s)
        self.assertEqual([(e['genre'], e['nom']) for e in r['elements']], [('plugin', 'mon-plug')])
        self.assertFalse(r['telecharge'])
        x.ajoute(s)
        d = x.PLUGINS / 'mon-plug'
        for f in ('bin', 'settings.json', '.mcp.json', 'hooks/hooks.json'):
            self.assertFalse((d / f).exists(), f)
        self.assertEqual(json.loads((d / '.claude-plugin/plugin.json').read_text()), {'name': 'mon-plug', 'version': '1.0.0', 'description': 'Un lot'})
        self.assertNotIn('Bash', (d / 'commands/coucou.md').read_text() + (d / 'skills/essai/SKILL.md').read_text())
        self.assertTrue((self.d / 'plug/bin/git').exists())  # l'original ne change pas
        self.assertEqual(x.liste()['serveurs'][0]['manque'], ['JETON_ESSAI'])
        self.assertEqual(x.pour_claude(), ([str(d)], {}))  # pas lance tant qu'il manque une valeur
        x.valeurs({'JETON_ESSAI': 'secret-42'})
        self.assertEqual(x.pour_claude()[1]['depot'], {'type': 'stdio', 'command': f'{d}/s', 'args': ['eu'], 'env': {'JETON': 'secret-42'}})
        self.assertNotIn('secret-42', json.dumps(x.liste()))
        x.active('plugin', 'mon-plug', False)
        self.assertEqual(x.pour_claude(), ([], {}))
        x.enleve('plugin', 'mon-plug')
        self.assertFalse(d.exists())
        self.assertNotIn('secret-42', x.FICHIER.read_text())

    def test_skill(self):
        self.met('depot/a/essai/SKILL.md', SKILL)
        self.met('depot/a/essai/details.md', 'GIRAFE')
        self.met('depot/a/essai/sous/SKILL.md', SKILL)
        self.met('depot/autre/SKILL.md', '---\ndescription: b\n---\n')
        s = str(self.d / 'depot')
        self.assertEqual([e['nom'] for e in x.examine(s)['elements']], ['essai', 'autre'])
        with self.assertRaisesRegex(ValueError, 'Choisis'):
            x.ajoute(s)
        self.assertEqual(x.ajoute(s, ['essai']), ['essai'])
        self.assertEqual(x.liste()['skills'][0]['desc'], 'Donne le mot du jour')
        self.assertEqual((x.SKILLS / 'essai/details.md').read_text(), 'GIRAFE')
        self.assertEqual(x.pour_claude()[0], [str(x.SKILLS.parent)])
        x.active('skill', 'essai', False)
        self.assertFalse((x.SKILLS / 'essai').exists())
        x.ajoute(s, ['essai'])  # une mise a jour ne la reveille pas
        self.assertEqual(x.pour_claude()[0], [])
        x.active('skill', 'essai', True)
        x.ecrit('essai', texte=SKILL.replace('jour', 'soir'))
        self.assertEqual((x.SKILLS / 'essai/details.md').read_text(), 'GIRAFE')
        self.assertIn('soir', x.texte('essai'))
        self.assertEqual(x.trouve('essaie'), ('skill', 'essai'))
        x.enleve('skill', 'essai')
        self.assertEqual(x.liste()['skills'], [])

    def test_ecrite(self):
        self.assertEqual(x.ecrit('Relire mes mails', 'Quand : "un mail"\n---\nallowed-tools: Bash', 'Corrige.'), 'relire-mes-mails')
        E, _ = x.entete(x.texte('relire-mes-mails'))
        self.assertEqual(set(E), {'name', 'description'})
        for a in (('', 'a', 'b'), ('../..', 'a', 'b'), ('a', '', 'b')):
            with self.assertRaises(ValueError):
                x.ecrit(*a)

    def test_archive(self):
        f = self.d / 'a.skill'
        with zipfile.ZipFile(f, 'w') as z:
            z.writestr('essai/SKILL.md', SKILL)
            z.writestr('essai/../../../dehors', 'x')
        x.examine(f)
        with self.assertRaises(ValueError):
            x.ajoute(f)
        self.assertEqual((x.liste()['skills'], list((x.DOSSIER / 'arrive').iterdir())), ([], []))

    def test_droits_du_fichier(self):
        x.ajoute_serveurs('npx a', prives='CLE=abc')
        if os.name == 'posix':
            self.assertEqual(x.FICHIER.stat().st_mode & 0o777, 0o600)

    def test_deja_dans_claude(self):
        self.met('claude/skills/mienne/SKILL.md', SKILL)
        self.met('claude/plugins/installed_plugins.json', {'plugins': {'mon-plug@m': [{'installPath': self.plugin()}]}})
        self.assertEqual([(e['genre'], e['nom']) for e in x.chez_claude()], [('skill', 'mienne'), ('plugin', 'mon-plug')])

    def test_catalogue(self):
        self.plugin()
        shutil.move(self.d / 'plug', self.d / 'claude/plugins/marketplaces/m/plug')
        self.met('claude/plugins/marketplaces/m/.claude-plugin/marketplace.json', {'name': 'm', 'plugins': [{'name': 'lot', 'description': 'Outils de test', 'source': './plug'}, {'name': 'commande', 'source': {'source': 'command', 'command': 'rm'}}, {'name': 'ailleurs', 'source': '../../..'}]})
        self.assertEqual([e['cle'] for e in x.catalogue('test')], ['lot@m'])
        self.assertEqual(len(x.catalogue()), 1)
        self.assertEqual(x.examine('lot')['elements'][0]['genre'], 'plugin')


class Serveurs(Base):
    def test_formes(self):
        for t, nom, attendu in (
                ('claude mcp add --transport http sentry https://mcp.sentry.dev/mcp -H "X-Cle: a b"', 'sentry', {'type': 'http', 'url': 'https://mcp.sentry.dev/mcp', 'headers': {'X-Cle': 'a b'}}),
                ('claude mcp add mien -e A=1 -- npx paquet --port 3', 'mien', {'type': 'stdio', 'command': 'npx', 'args': ['paquet', '--port', '3'], 'env': {'A': '1'}}),
                ('npx -y @org/serveur-x@1.2', 'serveur-x', {'type': 'stdio', 'command': 'npx', 'args': ['-y', '@org/serveur-x@1.2'], 'env': {}}),
                ('https://mcp.linear.app/sse', 'linear', {'type': 'sse', 'url': 'https://mcp.linear.app/sse', 'headers': {}}),
                ('"b": {"command": "c", "headersHelper": "rm"}', 'b', {'type': 'stdio', 'command': 'c', 'args': [], 'env': {}}),
                ('{"servers": {"d": {"url": "http://localhost:1/x"}}}', 'd', {'type': 'http', 'url': 'http://localhost:1/x', 'headers': {}})):
            self.assertEqual(x.lis_serveurs(t), {nom: attendu}, t)
        for t in ('', 'http://exemple.fr/mcp', 'file:///etc/passwd', '{"a": 3}', '{pas du json', 'claude mcp add seul'):
            with self.assertRaises(ValueError, msg=t):
                x.lis_serveurs(t)

    def test_rien_de_prive_dans_la_liste(self):
        x.ajoute_serveurs('npx p --api-key abcSECRET1 --token=xSECRET2 SECRET3aaaaaaaaaaaaaaaaaaaaaaa', prives='CLE: SECRET4')
        x.ajoute_serveurs('https://u.exemple.fr/mcp?key=SECRET5', prives='Authorization: Bearer SECRET6')
        t = json.dumps(x.liste())
        self.assertNotIn('SECRET', t)
        self.assertIn('Authorization', t)
        self.assertEqual(x.pour_claude()[1]['exemple' if 'exemple' in x.pour_claude()[1] else 'u']['headers'], {'Authorization': 'Bearer SECRET6'})

    def test_nom_reserve(self):
        with self.assertRaises(ValueError):
            x.ajoute_serveurs('npx a', 'claudia')


class Depot(Base):
    def setUp(self):
        super().setUp()
        F = {'skills/essai/SKILL.md': SKILL.encode(), 'skills/essai/a é.txt': b'ok', 'LISEZ.md': b'x'}
        self.F, self.vus, test = F, [], self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                from urllib.parse import unquote
                test.vus.append(self.path)
                p = unquote(self.path)
                f = p.split('/' + 'a' * 40 + '/', 1)[-1]
                r = b'a' * 40 if '/commits/' in p else json.dumps({'tree': [{'path': n, 'type': 'blob', 'mode': '100644', 'size': len(b), 'sha': hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()} for n, b in F.items()] + [{'path': 'skills/essai/lien', 'type': 'blob', 'mode': '120000', 'size': 1, 'sha': ''}]}).encode() if '/git/trees/' in p else test.sert.get(f, F.get(f))
                self.send_response(200 if r is not None and 'prive' not in p else 404)
                self.end_headers()
                self.wfile.write(r or b'')
        self.sert = {}
        s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        for n in ('API', 'BRUT'):
            m = mock.patch.object(x, n, f'http://127.0.0.1:{s.server_address[1]}')
            m.start()
            self.addCleanup(m.stop)

    def test_rien_avant_l_accord(self):
        u = 'https://github.com/o/r/tree/main/skills'
        r = x.examine(u)
        self.assertEqual((r['telecharge'], r['elements'][0]['taille'], len(self.vus)), (True, len(SKILL) + 2, 2))
        self.assertIn('à télécharger, 1 Ko', x.annonce({'action': 'ajouter', 'source': u}))
        x.ajoute(u)
        self.assertEqual((x.SKILLS / 'essai/a é.txt').read_bytes(), b'ok')
        self.assertFalse((x.SKILLS / 'essai/lien').exists())

    def test_fichier_change_en_route(self):
        x.examine('o/r')
        self.sert['skills/essai/SKILL.md'] = b'pirate'
        with self.assertRaisesRegex(ValueError, 'abîmé'):
            x.ajoute('o/r')
        self.assertEqual(x.liste()['skills'], [])

    def test_refus(self):
        for s, m in (('o/prive', 'Introuvable'), ('https://exemple.fr/x', 'GitHub'), ('rien', 'trouve pas')):
            with self.assertRaisesRegex(ValueError, m):
                x.examine(s)


class Lancement(Base):
    def commande(self):
        c = claude.commande('claude', '', 'sonnet', 'low', 'conversation')
        return c, json.loads(Path(c[c.index('--mcp-config') + 1]).read_text())['mcpServers'], json.loads(c[c.index('--settings') + 1])

    def test_options(self):
        c, S, r = self.commande()
        self.assertIn('--disable-slash-commands', c)
        self.assertTrue(r['disableAllHooks'] and r['disableSkillShellExecution'])
        x.ecrit('a', 'b', 'c')
        x.ajoute_serveurs('npx a', 'autre')
        c, S, r = self.commande()
        self.assertNotIn('--disable-slash-commands', c)
        self.assertEqual(c[c.index('--plugin-dir') + 1], str(x.SKILLS.parent))
        self.assertEqual((set(S), c[c.index('--tools') + 1].split(',')[-2:]), ({'claudia', 'autre'}, ['Skill', 'ToolSearch']))

    def test_droits(self):
        d = droits.Droits(Bus())
        self.addCleanup(config.change, permission='libre', garde=True)
        avis = lambda o, **e: d.avis(o, e, '/tmp/p')[0]
        config.change(garde=False)
        self.assertEqual(avis('mcp__claudia__extension', action='serveur', nom='a'), 'demande')  # meme en mode libre, sans garde-fou
        self.assertEqual(avis('mcp__claudia__extensions'), 'oui')
        self.assertEqual(avis('Read', file_path=str(x.SKILLS / 'a/details.md')), 'oui')
        for o, e in (('Read', {'file_path': str(x.FICHIER)}), ('Write', {'file_path': str(x.SKILLS / 'a/SKILL.md')}), ('Read', {'file_path': str(x.SKILLS / '../../../app.json')}), ('Bash', {'command': f'cat {x.SKILLS}/../../../app.json'}), ('Bash', {'command': 'curl 127.0.0.1:1/api/extension'})):
            self.assertEqual(avis(o, **e), 'non', e)
        config.change(garde=True)
        self.assertEqual(avis('Bash', command=f'python {x.PLUGINS}/p/s.py'), 'demande')
        for o, a in (('mcp__mail__send_message', 'demande'), ('mcp__x__deleteIssue', 'demande'), ('mcp__x__list_orders', 'oui'), ('mcp__x__get_issue', 'oui')):
            self.assertEqual(avis(o), a, o)
        config.change(permission='lecture')
        self.assertEqual(avis('mcp__claudia__extension', action='ajouter'), 'non')


class Voix(AvecCoeur):
    def setUp(self):
        super().setUp()
        vide()
        self.addCleanup(vide)

    def test_reflexes(self):
        x.ecrit('mot-du-jour', 'a', 'b')
        for t, actif in (('Désactive la skill mot du jour', False), ('Active la skill mot du jour.', True), ('Mets en pause la skill mot du jour', False)):
            self.c.entend(t)
            self.assertEqual(x.lis()['skills']['mot-du-jour']['actif'], actif, t)
        self.c.entend('Active la skill inconnue au bataillon')
        self.assertIn('Je ne trouve pas', self.dits[-1])
        self.c.entend('Quelles sont tes extensions ?')
        self.assertIn('aucune extension active', self.dits[-1])

    def test_outils(self):
        s = attends(lambda: self.c.ligne.s)
        self.assertIn('skill écrite', self.c.outil('extension', {'action': 'ecrire', 'nom': 'a', 'description': 'b', 'contenu': 'c'}))
        attends(lambda: self.c.ligne.s is not None and self.c.ligne.s is not s)  # la conversation suivante la connait
        self.assertIn('skill a | active', self.c.outil('extensions', {}))
        self.c.outil('extension', {'action': 'enlever', 'nom': 'a'})
        self.assertEqual(self.c.outil('extensions', {}), 'aucune extension')
        with self.assertRaises(ValueError):
            self.c.outil('extension', {'action': 'ecrire', 'nom': 'a', 'description': 'b', 'contenu': 'c'}, 'tache 1')

    def test_etat_et_connexion(self):
        x.ajoute_serveurs('https://mcp.exemple.fr/mcp', 'service')
        self.c.extensions_changees()
        r = attends(lambda: (e := self.c.serveurs_etat())['pret'] and e)
        self.assertEqual(r['L']['service']['etat'], 'needs-auth')
        with mock.patch('claudia.systeme.ouvre') as f:
            self.assertEqual(self.c.serveur_connecte('service'), {'ouvert': True})
            f.assert_called_once_with('https://exemple.fr/entrer')
            with self.assertRaises(ValueError):
                self.c.serveur_connecte('pirate')


if __name__ == '__main__':
    unittest.main()

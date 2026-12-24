"""Le dashboard et la landing dans un vrai navigateur : chaque page s'affiche, sans erreur, sans debordement. CLAUDIA_NAVIGATEUR=1 pour les lancer."""
import tests  # noqa: F401
import functools
import http.server
import os
import threading
import time
import unittest
from unittest import mock

from claudia import config
from tests.outils import attends
from tests.pilote import Pilote, chrome
from tests.test_modeles import L as LISTE, avec_liste
from tests.test_serveur import AvecServeur


@unittest.skipUnless(os.environ.get('CLAUDIA_NAVIGATEUR') == '1', 'CLAUDIA_NAVIGATEUR=1')
class Pages(AvecServeur):
    @classmethod
    def setUpClass(cls):
        cls.n = Pilote(chrome())
        cls.addClassCleanup(cls.n.ferme)

    def js(self, x):
        return self.n.calcule(self.o, x)

    def ouvre(self, url, large=1200):
        self.o = self.n.ouvre('about:blank')
        self.n.demande('Emulation.setDeviceMetricsOverride', self.o, width=large, height=800, deviceScaleFactor=1, mobile=large < 600)
        self.n.demande('Page.navigate', self.o, url=url)

    def clique(self, texte):
        attends(lambda: self.js(f'(b => b ? (b.click(), 1) : 0)([...document.querySelectorAll("button")].find(b => b.textContent.trim() === {texte!r} && !b.disabled))'))

    def montre(self, texte):
        attends(lambda: self.js(f'document.body.innerText.includes({texte!r})'))

    def propre(self):
        self.assertEqual(self.n.erreurs(self.o), [])
        self.assertLessEqual(self.js('document.documentElement.scrollWidth - innerWidth'), 0)

    def test_pages(self):
        self.c.note('claudia', 'Bonjour.\n\n### Titre\na | b\n```\n' + 'x' * 300 + '\n```\n<img src=x onerror="window.pirate=1">')
        for large in (1200, 375):
            self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}', large)
            for vue, texte in (('accueil', 'Bonjour.'), ('projets', 'boutique'), ('taches', 'Tâches de fond'), ('agenda', 'Notes et rappels'), ('activite', 'Activité'), ('extensions', 'Aucune skill pour'), ('reglages', "Demander avant l'irréversible"), ('aide', 'Premiers pas')):
                self.js(f'location.hash = {vue!r}')
                self.montre(texte)
                self.assertLessEqual(self.js('document.querySelector("#vue").scrollWidth - document.querySelector("#vue").clientWidth'), 0, (vue, large))
                self.propre()
        self.assertIsNone(self.js('window.pirate'))

    def test_usage(self):
        "Poser une question, refuser un accord, lancer les tests, changer de langue."
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}')
        self.montre('Que fait-on')
        self.js('(z => { z.value = "supprime le dossier"; z.dispatchEvent(new InputEvent("input")); document.querySelector(".saisie .fort").click() })(document.querySelector(".saisie textarea"))')
        self.montre('Je peux supprimer des fichiers')
        self.montre('rm -r vieux')
        self.clique('Refuser')
        self.montre('je ne touche à rien')
        self.js('location.hash = "projets"')
        self.clique('tests')
        self.montre('1 test en échec sur 2.')
        self.montre('FAILED (failures=1)')
        with mock.patch.dict(os.environ, {'CLAUDIA_LANGUE': 'en'}):
            self.anglais()

    def test_commande_plus_rapide_que_la_reponse(self):
        "La fin d'une commande arrive avant la reponse au clic : le resultat reste affiche."
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}&vue=projets')
        self.montre('Confier une tâche')
        self.js('(f => { window.fetch = async (u, o) => { const r = await f(u, o); if (String(u).includes("/api/lancer")) { await new Promise(x => setTimeout(x, 2500)); window.rendue = 1 } return r } })(window.fetch)')
        self.clique('tests')
        attends(lambda: self.js('window.rendue'))
        self.montre('1 test en échec sur 2.')
        self.propre()

    def anglais(self):
        self.c.bus.dit('reglages', **{**config.tout(), 'langue': 'en'})
        self.montre('Settings')
        self.propre()

    def test_modeles(self):
        "Tous les modeles, et les seuls niveaux que chacun accepte."
        avec_liste(self)
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}&vue=reglages')
        choix = '[...document.querySelectorAll("select")].find(s => [...s.options].some(o => o.value === "claude-opus-4-8"))'
        niveaux = f'[...{choix}.closest(".reglage").nextElementSibling.querySelectorAll("option")].map(o => o.value).join()'
        attends(lambda: self.js(f'!!{choix}'))
        self.assertEqual(self.js(f'{choix}.options.length'), len(LISTE) + 1)  # et « sonnet », choisi mais absent de cette liste
        for v, n in (('claude-opus-4-6', 'low,medium,high,max'), ('opus', 'low,medium,high,xhigh,max')):
            self.js(f'(s => {{ s.value = {v!r}; s.dispatchEvent(new Event("change")) }})({choix})')
            attends(lambda: config.lis('modele') == v and self.js(niveaux) == n, etat=lambda: (v, config.lis('modele'), self.js('[...document.querySelectorAll("select")].map(s => s.value + ":" + s.options.length).join()'), self.js('document.querySelector("#alertes").innerText'), self.n.erreurs(self.o)))
        self.js(f'(s => {{ s.value = "claude-haiku-4-5-20251001"; s.dispatchEvent(new Event("change")) }})({choix})')
        self.montre('Aucun pour ce modèle')
        self.propre()

    def test_extensions(self):
        "Ecrire une skill, la mettre en pause, ajouter un serveur avec une cle qui ne revient jamais, tout supprimer."
        from claudia import extensions as x
        from tests.test_extensions import vide
        vide()
        self.addCleanup(vide)
        met = lambda aide, v: attends(lambda: self.js(f'(z => z ? (z.value = {v!r}, 1) : 0)([...document.querySelectorAll(".champ")].find(c => c.innerText.startsWith({aide!r}))?.querySelector("input, textarea"))'))
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}&vue=extensions')
        self.clique('Écrire une skill')
        met('Nom', 'Mot du jour')
        met("Quand l'utiliser", '<img src=x onerror="window.pirate=1">')
        met("Ce qu'elle doit faire", 'Dis girafe.')
        self.clique('Créer la skill')
        self.montre('mot-du-jour')
        self.js('document.querySelector("[aria-label=\'Activer mot-du-jour\']").click()')
        attends(lambda: not x.lis()['skills']['mot-du-jour']['actif'])
        self.clique('Modifier')
        attends(lambda: self.js('document.querySelector("[aria-label=\'SKILL.md\']")?.value.includes("Dis girafe.")'))
        self.js('(z => { z.value += "Et souris."; z.focus() })(document.querySelector("[aria-label=\'SKILL.md\']"))')
        x.ecrit('autre', 'ajoutee ailleurs', 'x')
        self.c.extensions_changees()
        self.montre('ajoutee ailleurs')  # la liste a change, la saisie et le curseur restent
        self.assertTrue(self.js('document.activeElement.value?.endsWith("Et souris.")'))
        self.clique('Enregistrer')
        attends(lambda: 'Et souris.' in x.texte('mot-du-jour'))
        self.clique('Serveur MCP')
        met('Adresse, commande', 'https://mcp.service.fr/mcp')
        met('Clés', 'Authorization: Bearer SECRET')
        self.clique('Ajouter le serveur')
        self.montre('https://mcp.service.fr/mcp')
        self.montre('connexion à faire')
        self.assertNotIn('SECRET', self.js('document.documentElement.outerHTML'))
        self.js('window.confirm = () => true')
        for n in ('service', 'mot-du-jour', 'autre'):
            attends(lambda: self.js(f'(b => b ? (b.click(), 1) : 0)(document.querySelector("[aria-label=\'Supprimer {n}\']"))'))
            attends(lambda: self.js(f'!document.querySelector("[aria-label=\'Supprimer {n}\']")'))
        self.assertEqual((x.lis()['skills'], x.lis()['serveurs']), ({}, {}))
        self.assertIsNone(self.js('window.pirate'))
        self.propre()

    def test_mise_a_jour(self):
        "Une page ouverte pendant une mise a jour se recharge, sans perdre la question en cours."
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}')
        self.montre('Que fait-on')
        self.js('(z => { window.ancienne = 1; z.value = "ma question"; z.dispatchEvent(new InputEvent("input")) })(document.querySelector(".saisie textarea"))')
        with mock.patch('claudia.serveur._page', lambda: 'nouvelle'):
            time.sleep(1)  # le flux est ouvert
            self.s.fini = True  # le coeur redemarre : les flux se ferment
            self.c.bus.dit('rien')
            time.sleep(.3)
            self.s.fini = False
            attends(lambda: self.js('!window.ancienne && document.querySelector(".saisie textarea")?.value === "ma question"'))
        self.propre()

    def test_aide_et_detail(self):
        "La documentation se cherche ; le detail d'une tache suit son travail et mene a l'accord."
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}&vue=aide/voix')
        self.montre('Quatre façons de parler')
        self.js('(z => { z.value = "PERMISSIÓN irreversible"; z.dispatchEvent(new InputEvent("input")) })(document.querySelector("input[type=search]"))')
        self.montre('Les trois modes')
        self.assertFalse(self.js('document.body.innerText.includes("Dépannage")'))
        self.c.taches.lance('supprime le dossier vieux. ' + 'x' * 300 + ' FIN', self.p)
        attends(self.c.droits.en_attente)
        self.montre('Je peux supprimer des fichiers')
        self.js('location.hash = "taches/1"')
        self.montre('FIN')
        self.montre('rm -r vieux')
        self.montre('Attend ton accord')
        self.c.droits.reponds(self.c.droits.en_attente()[0]['id'], False)
        self.montre('refusé')
        self.montre('Compte rendu')
        self.assertTrue(self.js('[...document.querySelectorAll("details")].some(d => d.open)'))  # reste ouvert
        self.c.taches.lance('raconte sans fin', self.p)
        attends(lambda: self.c.taches.detail(2)['dit'])
        self.clique('Arrêter')
        attends(lambda: not self.c.taches.L)
        self.clique('Reprendre')
        attends(lambda: self.js('document.body.textContent.includes("Reprise avec mémoire")'))
        self.propre()

    def test_telecharger(self):
        "Le bouton dit la taille ; l'echec se voit."
        from claudia import installation
        self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}&vue=reglages')
        with mock.patch.object(installation, 'commande', lambda e: [os.sys.executable, '-c', 'raise SystemExit("pas de reseau")']):
            self.clique('Télécharger (63 Mo)')
            self.montre('pas de reseau')
        self.propre()

    def test_assistant(self):
        "Un PC vierge : l'assistant s'ouvre, installe ce qui est coche, ouvre le terminal, voit le compte, et ne revient plus."
        from claudia import installation, systeme
        from claudia.cerveau import claude
        ici, demandes = {'exe': None, 'compte': False}, []

        def installe(e):
            demandes.append(e)
            if e == 'claude':
                ici['exe'] = '/x/claude'
            return [os.sys.executable, '-c', 'raise SystemExit("pas de reseau")' if e == 'voix' else 'import time; time.sleep(.4)']
        config.change(assistant=True)
        with mock.patch.object(claude, 'programme', lambda: ici['exe']), mock.patch.object(claude, 'connecte', lambda exe=None: ici['compte'] if ici['exe'] else None), \
                mock.patch.object(installation, 'commande', installe), mock.patch.object(systeme, 'terminal', lambda c, *a: demandes.append(c) or True), mock.patch.object(installation.shutil, 'which', lambda x: None):
            self.c.verifie_compte()
            self.ouvre(f'http://127.0.0.1:{self.port}/?cle={self.s.cle}')
            self.montre('Préparons Claudia')
            attends(lambda: self.js('[...document.querySelectorAll("button")].some(b => b.textContent === "Se connecter" && b.disabled)'))
            for n in ('Git', 'Parole et écoute', 'Modèle de transcription'):
                self.js(f'(c => c && c.click())(document.querySelector(`input[aria-label="{n}"]`))')
            attends(lambda: self.js('[...document.querySelectorAll("button")].some(b => b.textContent === "Installer (393 Mo)")'))
            self.clique('Installer (393 Mo)')
            self.montre('pas de reseau')
            self.assertEqual(demandes, ['claude', 'voix'])
            self.clique('Se connecter')
            self.montre('termine dans le terminal')
            self.assertEqual(demandes[-1], ['/x/claude', 'auth', 'login'])
            ici['compte'] = True
            self.montre('connecté')
            self.clique('Commencer')
            attends(lambda: self.js('location.hash') == '#accueil')
            self.assertFalse(config.lis('assistant'))
        self.propre()

    def test_landing(self):
        class H(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=config.RACINE / 'site'))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        for large in (1200, 375):
            self.ouvre(f'http://127.0.0.1:{s.server_address[1]}/', large)
            self.montre('Garde les mains sur le code.')
            self.js('document.querySelector("[value=lecture]").click()')
            self.montre('en lecture seule. Douze journaux')
            self.js('document.querySelector("picture").scrollIntoView()')
            attends(lambda: self.js('document.querySelector("picture img").naturalWidth > 0'))
            self.propre()


if __name__ == '__main__':
    unittest.main()

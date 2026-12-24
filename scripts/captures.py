"""Refait les images du dashboard de la landing : vraie page, donnees inventees, faux Claude. Lancer depuis la racine : python scripts/captures.py"""
import base64
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import tests  # noqa: E402,F401  (en premier : il isole les donnees)
from claudia import config  # noqa: E402
from tests.outils import attends  # noqa: E402
from tests.test_serveur import AvecServeur  # noqa: E402
from tests.pilote import Pilote, chrome  # noqa: E402


class Captures(AvecServeur):
    def test_captures(self):
        c, t = self.c, time.time() - 600
        for qui, x in (('toi', 'Claudia, lance les tests.'), ('claudia', 'boutique : 1 test en échec sur 2.'), ('toi', 'Pourquoi celui-là échoue ?'),
                       ('claudia', "La remise est retirée comme un montant, alors que c'est un pourcentage : 10 % enlèvent 10 centimes au lieu de 10 euros.\n\n### Où regarder\nFonction | `total`, dans `panier.py`\nTest | `test_remise`, ajouté hier"), ('toi', 'Corrige-le.')):
            t += 40
            c.base.ajoute('echanges', t=t, qui=qui, texte=x, projet=str(self.p))
        c.rappels.ajoute(time.time() + 1500, 'Appeler Élodie')
        c.rappels.ajoute(time.time() + 90000, 'Envoyer la facture')
        c.base.ajoute('taches', t=t, fin=t + 90, projet=str(self.p), consigne='Documenter le module paiement', etat='finie', resultat='Fait.')
        self.s.coeur.executions.lance(self.p, 'tests')
        config.change(permission='demander')
        c.droits.juge('Edit', {'file_path': str(self.p / 'panier.py'), 'old_string': '    return sum(prix) - remise / 100', 'new_string': '    return sum(prix) * (1 - remise / 100)'}, self.p, 'conversation', lambda *a: None)
        n = Pilote(chrome())
        self.addCleanup(n.ferme)
        for theme, nom in (('clair', 'dashboard'), ('sombre', 'dashboard-sombre')):
            config.change(theme=theme)
            o = n.ouvre('about:blank')
            n.demande('Emulation.setDeviceMetricsOverride', o, width=1320, height=860, deviceScaleFactor=1.5, mobile=False)
            n.demande('Page.navigate', o, url=f'http://127.0.0.1:{self.port}/?cle={self.s.cle}')
            attends(lambda: n.calcule(o, '!!document.querySelector(".permission")'))
            time.sleep(1)
            n.demande('Target.activateTarget', targetId=n.demande('Target.getTargetInfo', o)['targetInfo']['targetId'])
            b = n.demande('Page.captureScreenshot', o, format='webp', quality=82)['data']
            f = config.RACINE / 'site' / f'{nom}.webp'
            f.write_bytes(base64.b64decode(b))
            print(f.name, f.stat().st_size // 1024, 'ko')


if __name__ == '__main__':
    unittest.main()

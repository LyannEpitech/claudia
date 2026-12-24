"""Ce que Claudia voit de l'ecran, et ou elle dessine.

Un programme a part (affichage/oeil_*.py) garde la derniere image en memoire. Il s'ouvre quand il faut voir et se ferme apres quelques minutes, sauf si le reglage « regard » le garde ouvert.
Chaque image donnee a Claude a un numero, sa « vue » : les coordonnees que Claude donne en retour sont celles des pixels de cette image."""
import base64
import itertools
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from claudia import config, systeme
from claudia.config import tr

REPOS, ACCORD = 180, 90         # secondes sans usage avant de fermer l'oeil ; delai pour accepter le partage d'ecran
DUREE, DUREE_MAX = 15, 120      # secondes d'un dessin
ECART = 26                      # difference moyenne (sur 255) sous un dessin : la page a change, il ne montre plus rien de juste
FORMES = ('cercle', 'cadre', 'fleche', 'trait', 'surligne', 'texte')
COULEURS = ('bleu', 'rose', 'jaune', 'vert', 'rouge')
JETON = config.chemin('partage-ecran.json')
# phrases ou l'image de l'ecran part avec la question, sans attendre que Claude la demande
PARLE_ECRAN = re.compile(r"\b(?:ecran|screen|entoure\w*|encercle\w*|fleches?|arrows?|surligne\w*|highlight|circle|(?:tu|t|you) (?:le |la |les |l )?(?:vois|see)|vois tu|regarde (?:ca|ici|la|moi ca|bien)|look (?:at this|here)|"
                         r"montre moi (?:ou|comment)|show me (?:where|how)|ou (?:est|sont|se trouve\w*|dois je|je (?:dois )?cliqu\w+|cliquer)|where (?:is|are|do i|should i)|(?:je )?clique\w* (?:ou|sur quoi)|"
                         r"(?:ce|cette|cet|ces|this|that|the) (?:fenetre|bouton|icone|onglet|menu|message|popup|image|window|button|icon|tab)|qu est ce (?:que c est|qui (?:s affiche|vient de se passer))|what (?:is this|just happened))\b")


def taille(l, h, cote, carres):
    "Comme dans oeil_linux.py, qui ne peut rien importer d'ici."
    e = min(1, cote / max(l, h))
    while -(-round(l * e) // 28) * -(-round(h * e) // 28) > carres:
        e *= .98
    return max(1, round(l * e)), max(1, round(h * e))


def limites(modele):
    "(grand cote, carres de 28 pixels) au-dela desquels Claude reduit l'image, ce qui fausserait les coordonnees."
    return (1568, 1568) if modele.startswith(('claude-haiku-4-5', 'claude-opus-4-6')) else (1920, 4784)


class Regard:
    def __init__(self, coeur):
        self.c, self.p, self.verrou, self.attente = coeur, None, threading.RLock(), {}
        self.n, self.vues, self.numero, self.usage, self.place, self.garde, self.dessin = itertools.count(1), {}, 0, 0, [], False, 0

    # --- l'oeil
    def ouvert(self):
        return systeme.WINDOWS and config.lis('regard') or bool(self.p and self.p.poll() is None)

    def sans_question(self):
        "Peut-on voir tout de suite, sans fenetre d'accord du bureau ?"
        return self.ouvert() or systeme.WINDOWS or not self._wayland() or os.path.exists(JETON)

    @staticmethod
    def _wayland():
        return os.environ.get('XDG_SESSION_TYPE') == 'wayland' or bool(os.environ.get('WAYLAND_DISPLAY'))

    @staticmethod
    def commande():
        py = next((x for x in ('/usr/bin/python3', shutil.which('python3')) if x and os.path.exists(x)), None)
        if not py:
            raise OSError('python3 introuvable')
        return [py, '-I', str(Path(__file__).with_name('affichage') / 'oeil_linux.py')]

    def ouvre(self):
        "Ouvre l'oeil s'il est ferme. Leve OSError avec une phrase a dire."
        self.usage = time.time()
        if systeme.WINDOWS:
            return
        with self.verrou:
            if self.ouvert():
                return
            self.garde = config.lis('regard')
            p = subprocess.Popen(self.commande(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding='utf8')
            try:
                jeton = json.loads(Path(JETON).read_text(encoding='utf8'))['jeton']
            except (OSError, ValueError, KeyError):
                jeton = None
            self._ecrit(p, {'memoire': self.garde, 'jeton': jeton, 'x11': not self._wayland()})
            minuteur = threading.Timer(ACCORD, p.kill)
            minuteur.start()
            try:
                r = json.loads(p.stdout.readline() or '{"erreur": "refus"}')
            finally:
                minuteur.cancel()
            if not r.get('pret'):
                p.kill()
                p.wait()
                self.c.log(f"regard : {r.get('erreur')} {r.get('detail', '')}")
                if r.get('erreur') != 'refus' and jeton:
                    Path(JETON).unlink(missing_ok=True)
                raise OSError({'refus': tr("Le partage d'écran n'a pas été accepté.", 'Screen sharing was not accepted.'),
                               'absent': tr("Il manque un programme pour voir l'écran : installe python3-gi et gstreamer1.0-pipewire.", 'A program is missing to see the screen: install python3-gi and gstreamer1.0-pipewire.')}
                              .get(r.get('erreur'), tr("Ce bureau ne permet pas de voir l'écran.", 'This desktop does not allow seeing the screen.')))
            if r.get('jeton'):
                d = os.open(JETON, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with open(d, 'w', encoding='utf8') as f:
                    json.dump({'jeton': r['jeton']}, f)
            self.place, self.p = r.get('place') or [], p
            self.c.bus.dit('cligne', _role='bulle')  # GNOME n'envoie la premiere image qu'au premier changement a l'ecran
            threading.Thread(target=self._lit, args=(p,), daemon=True).start()
            threading.Thread(target=self._veille, args=(p,), daemon=True).start()
        self.c.dit_etat()

    @staticmethod
    def _ecrit(p, d):
        p.stdin.write(json.dumps(d) + '\n')
        p.stdin.flush()

    def _lit(self, p):
        for ligne in p.stdout:
            r = json.loads(ligne)
            x = self.attente.pop(r.get('id'), None)
            if x:
                x[1].update(r)
                x[0].set()
            elif r.get('erreur') != 'ferme':
                self.c.log(f"regard : {r.get('erreur')} {r.get('detail', '')}")
            else:  # la personne a arrete le partage depuis le bureau : on ne rouvre pas dans son dos
                Path(JETON).unlink(missing_ok=True)
                if config.lis('regard'):
                    config.change(regard=False)
                    self.c.reglages_changes()
        p.wait()
        for i in list(self.attente):
            x = self.attente.pop(i, None)
            if x:
                x[0].set()
        self.c.dit_etat()

    def _veille(self, p):
        while p.poll() is None:
            time.sleep(1)
            if not config.lis('regard') and time.time() - self.usage > REPOS:
                self.ferme()

    def ferme(self):
        with self.verrou:
            p, self.p = self.p, None
        if p:
            try:
                p.stdin.close()
                p.wait(2)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()
        self.efface()

    def reglage(self):
        "Le reglage a change : ouvre, ferme, ou rouvre avec la memoire."
        if config.lis('regard'):
            if self.p and not self.garde:
                self.ferme()
            self.ouvre()
        elif self.p:
            self.ferme()

    def _demande(self, quoi, **k):
        self.ouvre()
        if systeme.WINDOWS:
            from claudia.affichage import oeil_windows as o
            return {'image': lambda **k: o.image(taille, **k), 'empreinte': o.empreinte, 'passe': lambda **k: {'L': []}}[quoi](**k)
        i, fini, r = next(self.n), threading.Event(), {}
        self.attente[i] = fini, r
        with self.verrou:
            if not self.p:
                raise OSError(tr("L'écran n'est plus partagé.", 'The screen is no longer shared.'))
            self._ecrit(self.p, {'id': i, 'quoi': quoi, **k})
        if not fini.wait(8) or 'r' not in r:
            self.attente.pop(i, None)
            raise OSError(r.get('erreur') or tr("Je n'arrive pas à voir l'écran.", 'I cannot see the screen.'))
        return r['r']

    # --- vues
    def _vue(self, x, type_='image/jpeg'):
        self.numero += 1
        self.vues[self.numero] = x['zone'], x['l'], x['h']
        for k in list(self.vues)[:-30]:
            del self.vues[k]
        return self.numero

    def voit(self, modele, vue=None, zone=None):
        "Image de l'ecran, ou d'un morceau : (type, base64, phrase pour Claude)."
        cote, carres = limites(modele)
        x = self._demande('image', zone=self.fraction(vue, zone) if zone else None, cote=cote, carres=carres)
        n = self._vue(x)
        return x.get('type', 'image/jpeg'), x['b64'], f"Vue {n} : {'morceau agrandi de ' if zone else ''}l'écran, {x['l']} × {x['h']} pixels. Coordonnées depuis le coin en haut à gauche de cette image."

    def passe(self, secondes, n=6):
        return self._demande('passe', secondes=max(1, min(30, secondes)), n=n)['L']

    def fraction(self, vue, zone):
        "[x1, y1, x2, y2] en pixels d'une vue -> fractions de l'ecran."
        if vue is None:
            vue = self.numero
        if vue not in self.vues:
            raise ValueError("vue inconnue ou trop ancienne : regarde de nouveau l'écran")
        (a, b, c, d), l, h = self.vues[vue]
        if len(zone) != 4 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and -l - h < v < 2 * (l + h) for v in zone):
            raise ValueError('zone attendue : [x1, y1, x2, y2] en pixels de la vue')
        return [round(o + min(1, max(0, v / t)) * (f - o), 5) for v, t, o, f in zip(zone, (l, h, l, h), (a, b, a, b), (c, d, c, d))]

    # --- dessins
    def dessine(self, formes, vue=None, secondes=DUREE, garder=False):
        if not self.c.bus.presents('bulle'):
            raise ValueError(tr("La bulle est arrêtée : rien ne peut être dessiné. Elle se rallume dans les réglages.", 'The bubble is stopped: nothing can be drawn. Turn it back on in the settings.'))
        if not isinstance(formes, list) or not 1 <= len(formes) <= 12:
            raise ValueError('de 1 à 12 formes')
        L = []
        for f in formes:
            if f.get('forme') not in FORMES or f.get('couleur', 'bleu') not in COULEURS:
                raise ValueError(f"forme parmi {', '.join(FORMES)} ; couleur parmi {', '.join(COULEURS)}")
            z = self.fraction(vue, f.get('zone') or ())
            if f['forme'] != 'trait':
                z = [min(z[0], z[2]), min(z[1], z[3]), max(z[0], z[2]), max(z[1], z[3])]
            L.append({'forme': f['forme'], 'zone': z, 'texte': str(f.get('texte') or '')[:120], 'couleur': f.get('couleur', 'bleu')})
        fin = time.time() + max(2, min(DUREE_MAX, float(secondes)))
        self.dessin += 1
        self.c.bus.dit('dessin', _role='bulle', formes=L, fin=fin, garder=bool(garder), place=self.place)
        threading.Thread(target=self._suit, args=(self.dessin, L, fin), daemon=True).start()
        return len(L)

    def _suit(self, n, L, fin):
        "Efface les dessins si ce qu'ils montrent a bouge ou disparu."
        Z = [[max(0, z[0] - .02), max(0, z[1] - .02), min(1, z[2] + .02), min(1, z[3] + .02)] for z in (f['zone'] for f in L)]
        try:
            time.sleep(.8)  # le temps que le dessin lui-meme soit a l'ecran
            debut = self._empreinte(Z)
            while time.time() < fin and n == self.dessin and self.ouvert():
                time.sleep(.4)
                if any(sum(abs(p - q) for p, q in zip(a, b)) / len(a) > ECART for a, b in zip(debut, self._empreinte(Z))):
                    if n == self.dessin:
                        self.efface()
                    return
        except (OSError, ValueError):
            pass  # l'oeil s'est ferme : le dessin finit a son heure

    def _empreinte(self, Z):
        return [base64.b64decode(x) for x in self._demande('empreinte', zones=Z)['L']]

    def efface(self):
        self.dessin += 1
        self.c.bus.dit('dessin', _role='bulle', formes=[], fin=0, garder=False, place=[])

"""La bulle : un petit bandeau en bas de l'ecran quand Claudia ecoute, reflechit, parle ou demande un accord, et sa fiche a droite.

Traversee par les clics, jamais active, invisible au repos. Rien n'est redessine si rien n'a change."""
import math
import queue
import sys
import threading
import time

from claudia import client, config, systeme
from claudia.affichage import dessins, toile
from claudia.config import tr

ENCRE, PAPIER, DOUX = '10131f', 'f3f5fc', '9aa3bd'
TEINTES = {'ecoute': '5b74ff', 'enregistre': 'ff5c8a', 'transcrit': 'ff5c8a', 'reflechit': '5b74ff', 'parle': '5b74ff', 'attend': 'ffb224'}
VISIBLES = ('enregistre', 'transcrit', 'reflechit', 'parle', 'attend')


def ecran(place=()):
    if systeme.WINDOWS:
        import ctypes
        u = ctypes.windll.user32
        return 0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    from claudia import x11
    return x11.ecran(place)


def onde(t, x, y, large, etat, teinte, temps):
    "La ligne de voix : plate quand Claudia attend, vivante quand elle parle ou ecoute."
    force = {'parle': 1, 'enregistre': .9, 'transcrit': .35, 'reflechit': .3, 'attend': .12}.get(etat, .1)
    n = 7
    for i in range(n):
        a = abs(math.sin(temps * (5 + i % 3) + i * 1.3)) * force * math.sin(math.pi * (i + .7) / (n + .4))
        h = 3 + 19 * a
        t.boite(x + i * large / n, y - h / 2, 3, h, 1.5, teinte)


def bandeau(t, etat, texte, e, temps):
    "Dessine et renvoie (largeur, hauteur)."
    t.efface()
    pol, x = toile.police('Segoe UI SemiBold', 16 * e), 74 * e
    libre = {'enregistre': tr("Je t'écoute", 'Listening'), 'transcrit': tr('Je comprends…', 'Got it…'), 'reflechit': tr('Je travaille…', 'Working…')}.get(etat)
    texte = texte if etat in ('parle', 'attend') and texte else libre or ''
    l, h = t.mesure(texte, pol, 560 * e)
    large, haut = min(x + l + 26 * e, t.w - 2), max(48 * e, h + 26 * e)
    t.boite(1, 1, large - 2, haut - 2, min(24 * e, haut / 2), (ENCRE, .94), (TEINTES.get(etat, DOUX), .55), 1.2)
    onde(t, 24 * e, haut / 2, 40 * e, etat, TEINTES.get(etat, DOUX), temps)
    t.texte(x, (haut - h) / 2, texte, pol, PAPIER, 560 * e)
    return large, haut


def panneau(t, titre, lignes, e):
    t.efface()
    gras, normal, petit, large, m = toile.police('Segoe UI SemiBold', 16 * e), toile.police('Segoe UI', 14 * e), toile.police('Segoe UI SemiBold', 12 * e), 340 * e, 18 * e

    def compose():
        y = m
        y += t.texte(m, y, titre, gras, PAPIER, large - 2 * m)[1] + 8 * e
        for a, b in lignes:
            if a:
                y += t.texte(m, y, a, petit, '8fa0ff', large - 2 * m)[1] + 1 * e
            y += t.texte(m, y, b, normal, PAPIER, large - 2 * m)[1] + 8 * e
        return y + m - 8 * e

    t.sec = True
    haut = min(compose(), t.h - 2)
    t.sec = False
    t.boite(1, 1, large - 2, haut - 2, 16 * e, (ENCRE, .95), ('5b74ff', .35), 1)
    compose()
    return large, haut


class Bulle:
    def __init__(self):
        self.z = ecran()
        if not self.z:
            raise OSError(tr("Pas d'écran X11 ou Xwayland.", 'No X11 or Xwayland screen.'))
        self.e = max(.9, min(1.6, self.z[3] / 1080))
        self.Q, self.etat, self.phrases, self.texte, self.fin, self.fiche, self.vu_fiche, self.question = queue.Queue(), 'coupe', [], '', 0, None, None, ''
        self.bande, self.volet = toile.Fenetre(), toile.Fenetre()
        self.tb, self.tv = toile.Toile(680 * self.e, 220 * self.e), toile.Toile(350 * self.e, 800 * self.e)
        self.calque, self.td, self.formes, self.fin_formes, self.place = toile.Fenetre(), None, [], 0, ()
        self.t0, self.cle, self.taille, self.perdu = time.time(), None, (1, 1), 0

    def ecoute(self):
        while True:
            for x in client.ecoute('bulle'):
                self.perdu = 0
                self.Q.put(x)
            self.Q.put(('perdu', {}))
            time.sleep(1)
            self.perdu += 1
            if self.perdu > 30:
                import os
                os._exit(0)

    def recoit(self, genre, d):
        t = time.time()
        if genre == 'etat':
            self.etat = d['etat']
        elif genre == 'phrase':
            self.phrases.append(d['texte'])
        elif genre in ('taire', 'perdu'):
            self.phrases, self.texte = [], ''
            if genre == 'perdu':
                self.etat = 'coupe'
        elif genre == 'permission':
            self.question = d['phrase']
        elif genre == 'permission_fin':
            self.question = ''
        elif genre == 'fiche':
            self.fiche = d
        elif genre == 'cligne':
            threading.Thread(target=self.cligne, daemon=True).start()
        elif genre == 'dessin':
            self.formes, self.fin_formes, self.place = (self.formes if d['garder'] else []) + d['formes'], d['fin'], d['place']
            self.dessine()
        if genre == 'phrase' and not self.texte:
            self.fin = t

    def cligne(self):
        "Un point presque transparent, une seconde : l'ecran « change », et la capture recoit sa premiere image."
        f, t = toile.Fenetre(), toile.Toile(2, 2)
        t.boite(0, 0, 2, 2, 1, ('808080', .02))
        for i in range(12):
            f.montre(t, self.z[0] + i % 2, self.z[1])
            time.sleep(.08)
        f.cache()

    def dessine(self):
        if self.td:
            self.td.ferme()
            self.td = None
        if not self.formes:
            return self.calque.cache()
        X, Y, L, H = ecran(self.place) or self.z
        x, y, l, h = dessins.cadre(self.formes, L, H, self.e)
        self.td = toile.Toile(l, h)
        dessins.peint(self.td, self.formes, L, H, self.e, x, y)
        self.calque.montre(self.td, X + x, Y + y)

    def tour(self):
        "Un pas ; renvoie combien de temps rien ne changera, sauf evenement."
        t = time.time()
        while not self.Q.empty():
            self.recoit(*self.Q.get_nowait())
        if self.phrases and t >= self.fin:
            self.texte = self.phrases.pop(0)
            self.fin = t + max(1.8, len(self.texte) / 15)
        elif t >= self.fin:
            self.texte = ''
        if self.formes:
            if t >= self.fin_formes:
                self.formes = []
                self.dessine()
            else:
                self.calque.montre(self.td, *self.calque.dernier[:2], neuve=False) if self.calque.dernier else self.dessine()
        etat = 'attend' if self.question else 'parle' if self.texte else self.etat
        visible = config.lis('bulle') and (etat in VISIBLES)
        if visible:
            l, h = bandeau(self.tb, etat, self.question or self.texte, self.e, t - self.t0)
            x, y, L, H = self.z
            self.bande.montre(self.tb, x + (L - l) / 2, y + H - h - 90 * self.e, l, h)
        else:
            self.bande.cache()
        f = self.fiche if self.fiche and t < self.fiche['fin'] and config.lis('bulle') else None
        if f and f is not self.vu_fiche:
            l, h = panneau(self.tv, f['titre'], f['lignes'], self.e)
            x, y, L, H = self.z
            self.volet.montre(self.tv, x + L - l - 28 * self.e, y + 80 * self.e, l, h)
        elif not f:
            self.volet.cache()
        self.vu_fiche = f
        return .05 if visible else max(.05, min([1] + ([f['fin'] - t] if f else []) + ([self.fin_formes - t] if self.formes else [])))


def main():
    toile.prepare()
    b = Bulle()
    threading.Thread(target=b.ecoute, daemon=True).start()
    print('pret', flush=True)
    erreur = None
    while True:
        attente = .2
        try:
            attente = b.tour()
            toile.messages()
        except Exception as x:
            if repr(x) != erreur:
                erreur = repr(x)
                print('erreur', erreur, flush=True)
        if attente <= .05:
            time.sleep(attente)
        else:  # au repos, on dort jusqu'au prochain evenement
            try:
                b.recoit(*b.Q.get(timeout=attente))
            except queue.Empty:
                pass


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

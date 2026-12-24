"""Cercles, cadres, fleches et textes que Claudia pose sur l'ecran pour montrer quelque chose. Les zones sont en fractions de l'ecran."""
import math

from claudia.affichage import toile

# Les couleurs de la bulle et du dashboard : cobalt pour Claudia, rose pour la voix de la personne, ambre pour l'attention, vert et rouge pour les verdicts.
TEINTES = {'bleu': '5b74ff', 'rose': 'ff5c8a', 'jaune': 'ffb224', 'vert': '4fd39c', 'rouge': 'ff8a80'}
ENCRE, PAPIER, PLEIN = '10131f', 'f3f5fc', '3346ff'
OMBRE = (ENCRE, .6)
LOGO = ((3, 16), (7, 16), (10, 9), (15, 24), (20, 5), (24, 16), (29, 16))  # la ligne de voix, dans un carre de 32


def _fleche(a, b, x, y, r):
    "Fleche ouverte aux bouts ronds, comme celle du bouton d'envoi : tige et pointe."
    q = math.atan2(y - b, x - a)
    return [((a, b), (x, y)), ((x - r * math.cos(q - .7), y - r * math.sin(q - .7)), (x, y), (x - r * math.cos(q + .7), y - r * math.sin(q + .7)))]


def _depart(cible, large, haut, longueur):
    "Ou commence une fleche vers cette zone : du cote ou il y a le plus de place."
    x0, y0, x1, y1 = cible
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = (1 if cx < large / 2 else -1), (1 if cy < haut / 2 else -1)
    if x1 - x0 > 3 * (y1 - y0) or min(cx, large - cx) > large * .3:  # zone large, ou au milieu : on arrive par dessus ou dessous
        bout = cx, (y1 if dy > 0 else y0) + 5 * dy
        return (bout[0] + dx * longueur * .45, bout[1] + dy * longueur), bout
    bout = (x1 if dx > 0 else x0) + 5 * dx, cy
    return (bout[0] + dx * longueur, bout[1] + dy * longueur * .45), bout


def prepare(formes, large, haut, e):
    "Traits a dessiner, en pixels d'ecran : liste de (genre, valeurs, teinte), et la place de chaque texte."
    L = []
    for f in formes:
        x0, y0, x1, y1 = (v * d for v, d in zip(f['zone'], (large, haut, large, haut)))
        c, genre, m = TEINTES[f['couleur']], f['forme'], 6 * e
        ancre = (x0 - m, y0 - m, x1 + m, y1 + m)
        if genre == 'cercle':  # l'ellipse passe hors des coins de la zone, sans trop s'en eloigner
            rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
            rx, ry = rx + max(m, min(.42 * rx, 26 * e)), ry + max(m, min(.42 * ry, 26 * e))
            v = (x0 + x1) / 2, (y0 + y1) / 2, rx, ry
            ancre = (v[0] - rx, v[1] - ry, v[0] + rx, v[1] + ry)
        elif genre == 'cadre':
            v = ancre
        elif genre == 'fleche':
            v = _depart((x0, y0, x1, y1), large, haut, 110 * e)
            ancre = (v[0][0], v[0][1], v[0][0], v[0][1])
        elif genre == 'trait':
            v = (x0, y0), (x1, y1)
            ancre = (x0, y0, x0, y0)
        else:
            v = x0, y0, x1, y1
        L.append((genre, v, c, f['texte'], ancre))
    return L


def etiquette(t, texte, ancre, large, haut, e, prises, dessus=False):
    "Place d'un texte pres de sa forme : dessous, dessus, puis dedans, sans sortir de l'ecran ni couvrir un autre texte."
    pol = toile.police('Segoe UI SemiBold', 16 * e)
    l, h = t.mesure(texte, pol, 380 * e)
    if len(texte) < 3:  # un numero d'etape : la pastille du dashboard
        l = h = max(l, h) + 8 * e
    else:
        l, h = l + 58 * e, h + 16 * e
    x = max(6, min(large - l - 6, (ancre[0] + ancre[2]) / 2 - l / 2))
    bas, hauts = (ancre[3] + 9 * e, ancre[3] + h + 15 * e), (ancre[1] - h - 9 * e, ancre[1] - 2 * h - 15 * e)
    for y in (hauts + bas if dessus else (bas[0], hauts[0], bas[1], hauts[1])) + (ancre[1] + 8 * e,):
        if 4 <= y <= haut - h - 4 and not any(x < b[0] + b[2] and b[0] < x + l and y < b[1] + b[3] and b[1] < y + h for b in prises):
            break
    y = max(4, min(haut - h - 4, y))
    prises.append((x, y, l, h))
    return x, y, l, h, pol


def peint(t, formes, large, haut, e, dx=0, dy=0):
    "Dessine tout, decale de (-dx, -dy)."
    ep = 3.4 * e
    traits = (OMBRE, ep + 3 * e), (None, ep)  # un lisere d'encre, puis la teinte : lisible sur fond clair comme sombre
    prises = [(z[0] * large, z[1] * haut, (z[2] - z[0]) * large, (z[3] - z[1]) * haut) for z in (f['zone'] for f in formes if f['forme'] not in ('texte', 'trait'))]  # un texte ne cache jamais ce qu'on montre
    L = prepare(formes, large, haut, e)
    for genre, v, c, _, _ in L:
        if genre == 'cercle':
            for q, g in traits:
                t.ellipse(v[0] - dx, v[1] - dy, v[2], v[3], None, q or c, g)
        elif genre == 'cadre':
            for q, g in traits:
                t.boite(v[0] - dx, v[1] - dy, v[2] - v[0], v[3] - v[1], 14 * e, None, q or c, g)
        elif genre == 'surligne':
            t.boite(v[0] - dx, v[1] - dy, v[2] - v[0], v[3] - v[1], 8 * e, (c, .3))
        elif genre in ('fleche', 'trait'):
            a, b, x, y = v[0][0] - dx, v[0][1] - dy, v[1][0] - dx, v[1][1] - dy
            for q, g in traits:
                t.trace(_fleche(a, b, x, y, 20 * e) if genre == 'fleche' else [((a, b), (x, y))], q or c, g)
    for genre, v, c, texte, ancre in L:
        if texte:
            x, y, l, h, pol = etiquette(t, texte, ancre, large, haut, e, prises, genre == 'fleche' and v[0][1] < v[1][1])
            x, y = x - dx, y - dy
            if len(texte) < 3:
                t.boite(x, y, l, h, h / 2, PLEIN if c == TEINTES['bleu'] else c, OMBRE, 1.5 * e)
                t.texte(x + l / 2, y + 4 * e, texte, pol, 'ffffff' if c == TEINTES['bleu'] else ENCRE, None, 1)
            else:  # la bulle de Claudia, en petit
                t.boite(x, y, l, h, min(24 * e, h / 2), (ENCRE, .94), (c, .55), 1.2)
                k = 20 * e / 32
                t.trace([[(x + 14 * e + a * k, y + h / 2 + (b - 15) * k) for a, b in LOGO]], c, 1.9 * e)
                t.texte(x + 42 * e, y + 8 * e, texte, pol, PAPIER, 380 * e)


def cadre(formes, large, haut, e):
    "Plus petite fenetre qui contient tout : x, y, largeur, hauteur."
    X, Y, marge = [], [], 30 * e
    for genre, v, _, texte, ancre in prepare(formes, large, haut, e):
        P = [(ancre[0], ancre[1]), (ancre[2], ancre[3])] + (list(v) if genre in ('fleche', 'trait') else [])
        X += [p[0] for p in P] + ([ancre[0] - 225 * e, ancre[2] + 225 * e] if texte else [])
        Y += [p[1] for p in P] + ([ancre[1] - 200 * e, ancre[3] + 200 * e] if texte else [])
    x, y = max(0, int(min(X) - marge)), max(0, int(min(Y) - marge))
    return x, y, min(large - x, int(max(X) + marge) - x), min(haut - y, int(max(Y) + marge) - y)

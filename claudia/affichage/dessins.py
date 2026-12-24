"""Cercles, cadres, fleches et textes que Claudia pose sur l'ecran pour montrer quelque chose. Les zones sont en fractions de l'ecran."""
import math

from claudia.affichage import toile

TEINTES = {'rouge': 'ff3b5c', 'bleu': '4f7dff', 'vert': '1fc46b', 'jaune': 'ffc21a'}
OMBRE = ('0b0e18', .55)


def _pointe(t, x, y, a, r, couleur, ombre):
    "Pointe de fleche dont le bout est en (x, y), dirigee vers l'angle a."
    for e, q in ((2.5, ombre), (0, couleur)):
        bout = x + e * math.cos(a), y + e * math.sin(a)
        cotes = [(x - (r + e) * math.cos(a + s * .48), y - (r + e) * math.sin(a + s * .48)) for s in (-1, 1)]
        t.poly([bout, *cotes], q)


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
    pol = toile.police('Segoe UI SemiBold', 17 * e)
    l, h = t.mesure(texte, pol, 380 * e)
    l, h = l + 22 * e, h + 12 * e
    x = max(6, min(large - l - 6, (ancre[0] + ancre[2]) / 2 - l / 2))
    bas, hauts = (ancre[3] + 8 * e, ancre[3] + h + 14 * e), (ancre[1] - h - 8 * e, ancre[1] - 2 * h - 14 * e)
    for y in (hauts + bas if dessus else (bas[0], hauts[0], bas[1], hauts[1])) + (ancre[1] + 8 * e,):
        if 4 <= y <= haut - h - 4 and not any(x < b[0] + b[2] and b[0] < x + l and y < b[1] + b[3] and b[1] < y + h for b in prises):
            break
    y = max(4, min(haut - h - 4, y))
    prises.append((x, y, l, h))
    return x, y, l, h, pol


def peint(t, formes, large, haut, e, dx=0, dy=0):
    "Dessine tout, decale de (-dx, -dy)."
    ep = 4 * e
    prises = [(z[0] * large, z[1] * haut, (z[2] - z[0]) * large, (z[3] - z[1]) * haut) for z in (f['zone'] for f in formes if f['forme'] not in ('texte', 'trait'))]  # un texte ne cache jamais ce qu'on montre
    L = prepare(formes, large, haut, e)
    for genre, v, c, _, _ in L:
        if genre == 'cercle':
            for q, g in ((OMBRE, ep + 4), (c, ep)):
                t.ellipse(v[0] - dx, v[1] - dy, v[2], v[3], None, q, g)
        elif genre in ('cadre', 'surligne'):
            q = v[0] - dx, v[1] - dy, v[2] - v[0], v[3] - v[1]
            if genre == 'surligne':
                t.boite(*q, 4 * e, (c, .33))
            else:
                for couleur, g in ((OMBRE, ep + 4), (c, ep)):
                    t.boite(*q, 8 * e, None, couleur, g)
        elif genre in ('fleche', 'trait'):
            (a, b), (x, y) = v
            a, b, x, y = a - dx, b - dy, x - dx, y - dy
            angle, r = math.atan2(y - b, x - a), 20 * e
            fx, fy = (x - r * .7 * math.cos(angle), y - r * .7 * math.sin(angle)) if genre == 'fleche' else (x, y)
            for couleur, g in ((OMBRE, ep + 5), (c, ep + 1)):
                t.ligne(a, b, fx, fy, couleur, g)
            if genre == 'fleche':
                _pointe(t, x, y, angle, r, c, OMBRE)
    for genre, v, c, texte, ancre in L:
        if texte:
            x, y, l, h, pol = etiquette(t, texte, ancre, large, haut, e, prises, genre == 'fleche' and v[0][1] < v[1][1])
            t.boite(x - dx, y - dy, l, h, 9 * e, ('10131f', .95), c, 1.6 * e)
            t.texte(x - dx + 11 * e, y - dy + 6 * e, texte, pol, 'f3f5fc', 380 * e)


def cadre(formes, large, haut, e):
    "Plus petite fenetre qui contient tout : x, y, largeur, hauteur."
    X, Y, marge = [], [], 30 * e
    for genre, v, _, texte, ancre in prepare(formes, large, haut, e):
        P = [(ancre[0], ancre[1]), (ancre[2], ancre[3])] + (list(v) if genre in ('fleche', 'trait') else [])
        X += [p[0] for p in P] + ([ancre[0] - 210 * e, ancre[2] + 210 * e] if texte else [])
        Y += [p[1] for p in P] + ([ancre[1] - 200 * e, ancre[3] + 200 * e] if texte else [])
    x, y = max(0, int(min(X) - marge)), max(0, int(min(Y) - marge))
    return x, y, min(large - x, int(max(X) + marge) - x), min(haut - y, int(max(Y) + marge) - y)

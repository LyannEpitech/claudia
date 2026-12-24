"""Dessin par-dessus les autres fenetres sous Linux : cairo et Pango pour l'image, X11 pour la fenetre. Voir claudia.affichage.toile."""
import ctypes
import os
from math import pi

from claudia import x11

H, D, I, U, L = ctypes.c_void_p, ctypes.c_double, ctypes.c_int, ctypes.c_uint, ctypes.c_ulong
c, pg, pc, o = (ctypes.CDLL(n) for n in ('libcairo.so.2', 'libpango-1.0.so.0', 'libpangocairo-1.0.so.0', 'libgobject-2.0.so.0'))
for f, r, a in (
        (c.cairo_image_surface_create, H, [I, I, I]), (c.cairo_create, H, [H]), (c.cairo_destroy, None, [H]), (c.cairo_surface_destroy, None, [H]), (c.cairo_surface_flush, None, [H]),
        (c.cairo_surface_write_to_png, I, [H, ctypes.c_char_p]), (c.cairo_set_operator, None, [H, I]), (c.cairo_paint, None, [H]), (c.cairo_paint_with_alpha, None, [H, D]),
        (c.cairo_set_source_rgba, None, [H, D, D, D, D]), (c.cairo_set_source_surface, None, [H, H, D, D]), (c.cairo_new_path, None, [H]), (c.cairo_new_sub_path, None, [H]),
        (c.cairo_close_path, None, [H]), (c.cairo_arc, None, [H, D, D, D, D, D]), (c.cairo_move_to, None, [H, D, D]), (c.cairo_line_to, None, [H, D, D]), (c.cairo_curve_to, None, [H, D, D, D, D, D, D]), (c.cairo_fill_preserve, None, [H]),
        (c.cairo_stroke, None, [H]), (c.cairo_set_line_width, None, [H, D]), (c.cairo_set_line_cap, None, [H, I]), (c.cairo_set_line_join, None, [H, I]), (c.cairo_xlib_surface_create, H, [H, L, H, I, I]),
        (pg.pango_font_description_from_string, H, [ctypes.c_char_p]), (pg.pango_font_description_set_absolute_size, None, [H, D]), (pg.pango_layout_set_font_description, None, [H, H]),
        (pg.pango_layout_set_text, None, [H, ctypes.c_char_p, I]), (pg.pango_layout_set_width, None, [H, I]), (pg.pango_layout_set_wrap, None, [H, I]), (pg.pango_layout_set_alignment, None, [H, I]),
        (pg.pango_layout_get_size, None, [H, H, H]), (pc.pango_cairo_create_layout, H, [H]), (pc.pango_cairo_show_layout, None, [H, H]), (o.g_object_unref, None, [H])):
    f.restype, f.argtypes = r, a

# les polices de Windows citees par l'affichage, puis ce qu'on trouve sous Linux, de la plus proche a la plus courante
FAMILLES = 'Bahnschrift, Barlow, Ubuntu Sans, Ubuntu, Noto Sans, DejaVu Sans, Sans'
_polices = {}


def prepare():
    "A appeler une fois, avant d'ouvrir une fenetre."


def couleur(x):
    "'rrggbb', ou ('rrggbb', opacite de 0 a 1)."
    x, a = x if isinstance(x, tuple) else (x, 1)
    return *(int(x[i:i + 2], 16) / 255 for i in (0, 2, 4)), a


def police(nom, taille):
    q = ('SemiBold' if 'SemiBold' in nom else '', round(taille * 4))
    if q not in _polices:
        _polices[q] = pg.pango_font_description_from_string(f'{FAMILLES} {q[0]}'.strip().encode())
        pg.pango_font_description_set_absolute_size(_polices[q], taille * 1024)
    return _polices[q]


class Toile:
    """Image transparente. Avec sec=True, rien n'est dessine : on mesure seulement (pour connaitre la hauteur avant de poser le fond)."""

    def __init__(self, large, haut):
        self.w, self.h, self.sec = int(large), int(haut), False
        self.image = c.cairo_image_surface_create(0, self.w, self.h)
        self.g = c.cairo_create(self.image)
        c.cairo_set_line_cap(self.g, 1)
        c.cairo_set_line_join(self.g, 1)

    def efface(self):
        c.cairo_set_operator(self.g, 0)
        c.cairo_paint(self.g)
        c.cairo_set_operator(self.g, 2)

    def _peint(self, fond, bord, ep):
        if fond:
            c.cairo_set_source_rgba(self.g, *couleur(fond))
            c.cairo_fill_preserve(self.g)
        if bord:
            c.cairo_set_source_rgba(self.g, *couleur(bord))
            c.cairo_set_line_width(self.g, ep)
            c.cairo_stroke(self.g)
        c.cairo_new_path(self.g)

    def boite(self, x, y, l, h, r, fond=None, bord=None, ep=1):
        if self.sec:
            return
        r = max(.5, min(r, l / 2, h / 2))
        c.cairo_new_sub_path(self.g)
        for i, (a, b) in enumerate(((x + r, y + r), (x + l - r, y + r), (x + l - r, y + h - r), (x + r, y + h - r))):
            c.cairo_arc(self.g, a, b, r, pi + i * pi / 2, 1.5 * pi + i * pi / 2)
        c.cairo_close_path(self.g)
        self._peint(fond, bord, ep)

    def cercle(self, x, y, r, fond=None, bord=None, ep=1):
        if not self.sec:
            c.cairo_new_sub_path(self.g)
            c.cairo_arc(self.g, x, y, r, 0, 2 * pi)
            self._peint(fond, bord, ep)

    def ellipse(self, x, y, rx, ry, fond=None, bord=None, ep=1):
        if not self.sec:
            a, b = .5523 * rx, .5523 * ry
            c.cairo_move_to(self.g, x + rx, y)
            for q in ((rx, b, a, ry, 0, ry), (-a, ry, -rx, b, -rx, 0), (-rx, -b, -a, -ry, 0, -ry), (a, -ry, rx, -b, rx, 0)):
                c.cairo_curve_to(self.g, *(v + (y if i % 2 else x) for i, v in enumerate(q)))
            c.cairo_close_path(self.g)
            self._peint(fond, bord, ep)

    def arc(self, x, y, r, debut, angle, bord, ep):
        if not self.sec:
            c.cairo_new_sub_path(self.g)
            c.cairo_arc(self.g, x, y, r, debut * pi / 180, (debut + angle) * pi / 180)
            self._peint(None, bord, ep)

    def poly(self, points, fond):
        if not self.sec:
            c.cairo_move_to(self.g, *points[0])
            for q in points[1:]:
                c.cairo_line_to(self.g, *q)
            c.cairo_close_path(self.g)
            self._peint(fond, None, 0)

    def ligne(self, x1, y1, x2, y2, bord, ep=1):
        if not self.sec:
            c.cairo_move_to(self.g, x1, y1)
            c.cairo_line_to(self.g, x2, y2)
            self._peint(None, bord, ep)

    def trace(self, lignes, bord, ep=1):
        "Lignes brisees peintes d'un seul coup : leurs croisements ne foncent pas."
        if not self.sec:
            for L in lignes:
                c.cairo_move_to(self.g, *L[0])
                for q in L[1:]:
                    c.cairo_line_to(self.g, *q)
            self._peint(None, bord, ep)

    def _bloc(self, t, pol, large, align=0):
        "Texte mis en page : (bloc Pango a liberer, largeur, hauteur)."
        b, l, h = pc.pango_cairo_create_layout(self.g), I(), I()
        pg.pango_layout_set_font_description(b, pol)
        q = t.encode('utf8', 'replace')
        pg.pango_layout_set_text(b, q, len(q))
        pg.pango_layout_set_wrap(b, 2)  # entre les mots, sinon dans le mot
        pg.pango_layout_set_alignment(b, align)
        pg.pango_layout_set_width(b, max(1, round(large * 1024)))
        pg.pango_layout_get_size(b, ctypes.byref(l), ctypes.byref(h))
        return b, l.value / 1024, h.value / 1024

    def mesure(self, t, pol, large=4000):
        b, l, h = self._bloc(t, pol, large)
        o.g_object_unref(b)
        return l, h

    def texte(self, x, y, t, pol, couleur_, large=None, align=0):
        "align : 0 a gauche, 1 centre, 2 a droite (x est alors le bord droit, ou le milieu). Renvoie (largeur, hauteur)."
        L_, haut = self.mesure(t, pol, large or 4000)
        if not self.sec:
            l = (large or L_) + 2
            b, _, _ = self._bloc(t, pol, l, align)
            c.cairo_set_source_rgba(self.g, *couleur(couleur_))
            c.cairo_move_to(self.g, x - (0 if not align else l / 2 if align == 1 else l), y)
            pc.pango_cairo_show_layout(self.g, b)
            c.cairo_new_path(self.g)
            o.g_object_unref(b)
        return L_, haut

    def pose(self, autre, x, y):
        "Dessine une autre toile par-dessus celle-ci."
        c.cairo_set_source_surface(self.g, autre.image, int(x), int(y))
        c.cairo_paint(self.g)

    def png(self, sortie):
        if c.cairo_surface_write_to_png(self.image, os.fsencode(sortie)):
            raise OSError('image non ecrite')

    def ferme(self):
        if self.g:
            c.cairo_destroy(self.g)
            c.cairo_surface_destroy(self.image)
            self.g = None


class VISUEL(ctypes.Structure):
    _fields_ = [('visual', H), ('id', L), ('screen', I), ('depth', I), ('class', I), ('r', L), ('g', L), ('b', L), ('n', I), ('bits', I)]


class ATTRIBUTS(ctypes.Structure):
    _fields_ = [('fond_image', L), ('fond', L), ('bord_image', L), ('bord', L), ('bit_g', I), ('win_g', I), ('store', I), ('plans', L), ('pixel', L), ('sous', I), ('evenements', ctypes.c_long),
                ('sans', ctypes.c_long), ('libre', I), ('couleurs', L), ('curseur', L)]


_fenetres = {}


def _serveur():
    k = x11.connexion()
    if not k:
        raise OSError("affichage : pas de serveur X (DISPLAY)")
    x, _, d = k
    if 'v' not in _fenetres:
        for f, r, a in (
                (x.XDefaultScreen, I, [H]), (x.XMatchVisualInfo, I, [H, I, I, I, H]), (x.XCreateColormap, L, [H, L, H, I]), (x.XCreateWindow, L, [H, L, I, I, U, U, U, I, U, H, L, H]),
                (x.XStoreName, I, [H, L, ctypes.c_char_p]), (x.XMapRaised, I, [H, L]), (x.XUnmapWindow, I, [H, L]), (x.XMoveResizeWindow, I, [H, L, I, I, U, U]), (x.XPending, I, [H]), (x.XNextEvent, I, [H, H])):
            f.restype, f.argtypes = r, a
        v = VISUEL()
        if not x.XMatchVisualInfo(d, x.XDefaultScreen(d), 32, 4, ctypes.byref(v)):
            raise OSError('affichage : transparence indisponible')
        _fenetres['v'] = v, x.XCreateColormap(d, x.XDefaultRootWindow(d), v.visual, 0)
    return x, d, *_fenetres['v']


class Fenetre:
    def __init__(self):
        with x11.VERROU:
            x, d, v, couleurs = _serveur()
            # hors du gestionnaire de fenetres : jamais activee, toujours devant, absente des listes
            a = ATTRIBUTS(evenements=1 << 15, libre=1, couleurs=couleurs)
            self.h = x.XCreateWindow(d, x.XDefaultRootWindow(d), 0, 0, 1, 1, 0, 32, 1, v.visual, 1 << 1 | 1 << 3 | 1 << 9 | 1 << 11 | 1 << 13, ctypes.byref(a))
            x.XStoreName(d, self.h, b'Claudia')
            forme = ctypes.CDLL('libXext.so.6')
            forme.XShapeCombineRectangles.argtypes = [H, L, I, I, I, H, I, I, I]
            forme.XShapeCombineRectangles(d, self.h, 2, 0, 0, None, 0, 0, 0)  # zone de clic vide : la souris passe au travers
        self.vue, self.dernier = False, None
        _fenetres[self.h] = self

    def montre(self, t, x, y, large=None, haut=None, alpha=1.0, neuve=True):
        "Pose l'image a l'ecran. neuve=False : le dessin n'a pas change, on ne fait rien si la place non plus."
        q = (int(x), int(y), max(1, int(large or t.w)), max(1, int(haut or t.h)), round(255 * alpha))
        if self.vue and not neuve and q == self.dernier:
            return
        with x11.VERROU:
            X, d, v, _ = _serveur()
            if not self.dernier or q[:4] != self.dernier[:4]:
                X.XMoveResizeWindow(d, self.h, *q[:4])
            if not self.vue:
                X.XMapRaised(d, self.h)
            c.cairo_surface_flush(t.image)
            s = c.cairo_xlib_surface_create(d, self.h, v.visual, q[2], q[3])
            g = c.cairo_create(s)
            c.cairo_set_operator(g, 0)
            c.cairo_paint(g)
            c.cairo_set_operator(g, 2)
            c.cairo_set_source_surface(g, t.image, 0, 0)
            c.cairo_paint_with_alpha(g, alpha)
            c.cairo_destroy(g)
            c.cairo_surface_destroy(s)
            X.XFlush(d)
        self.dernier, self.vue = q, True

    def cache(self):
        if self.vue:
            with x11.VERROU:
                X, d, *_ = _serveur()
                X.XUnmapWindow(d, self.h)
                X.XFlush(d)
            self.vue = False


def messages():
    "A appeler souvent : une fenetre decouverte doit etre redessinee."
    e = (ctypes.c_long * 24)()
    with x11.VERROU:
        x, d, *_ = _serveur()
        while x.XPending(d):
            x.XNextEvent(d, ctypes.byref(e))
            f = _fenetres.get(e[4] & 0xffffffff)
            if e[0] & 0xffffffff == 12 and f:
                f.dernier = None  # redessinee au prochain tour

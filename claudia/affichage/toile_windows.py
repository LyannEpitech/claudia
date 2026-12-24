"""Dessin par-dessus les autres fenetres sous Windows. Voir claudia.affichage.toile. Texte et formes lisses, vraie transparence. Rien d'autre que Windows (GDI+ et fenetres superposees).

Toile = une image ou l'on dessine. Fenetre = une fenetre sans bord, traversee par les clics, qui ne prend jamais le clavier."""
import ctypes
from ctypes import wintypes as w

u, g, k, p = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32'), ctypes.WinDLL('kernel32'), ctypes.WinDLL('gdiplus')
H, F, I, N = ctypes.c_void_p, ctypes.c_float, ctypes.c_int, ctypes.c_uint32
PH = ctypes.POINTER(H)
PNG = (ctypes.c_ubyte * 16)(0x06, 0xF4, 0x7C, 0x55, 0x04, 0x1A, 0xD3, 0x11, 0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E)
PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, H, w.UINT, w.WPARAM, w.LPARAM)


class RECTF(ctypes.Structure):
    _fields_ = [(n, F) for n in ('x', 'y', 'w', 'h')]


class BMI(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('w', w.LONG), ('h', w.LONG), ('plans', w.WORD), ('bits', w.WORD), ('comp', w.DWORD), ('taille', w.DWORD), ('px', w.LONG), ('py', w.LONG), ('u', w.DWORD), ('i', w.DWORD)]


class MELANGE(ctypes.Structure):
    _fields_ = [('op', ctypes.c_ubyte), ('drapeaux', ctypes.c_ubyte), ('alpha', ctypes.c_ubyte), ('format', ctypes.c_ubyte)]


class CLASSE(ctypes.Structure):
    _fields_ = [('style', w.UINT), ('proc', PROC), ('a', I), ('b', I), ('inst', H), ('icone', H), ('curseur', H), ('fond', H), ('menu', w.LPCWSTR), ('nom', w.LPCWSTR)]


for f, r, a in (
        (p.GdiplusStartup, I, [H, H, H]), (p.GdipCreateBitmapFromScan0, I, [I, I, I, I, H, PH]), (p.GdipGetImageGraphicsContext, I, [H, PH]), (p.GdipSetSmoothingMode, I, [H, I]),
        (p.GdipSetTextRenderingHint, I, [H, I]), (p.GdipSetPixelOffsetMode, I, [H, I]), (p.GdipGraphicsClear, I, [H, N]), (p.GdipCreateSolidFill, I, [N, PH]), (p.GdipDeleteBrush, I, [H]),
        (p.GdipCreatePen1, I, [N, F, I, PH]), (p.GdipDeletePen, I, [H]), (p.GdipSetPenLineCap197819, I, [H, I, I, I]), (p.GdipSetPenLineJoin, I, [H, I]), (p.GdipStartPathFigure, I, [H]), (p.GdipAddPathLine2, I, [H, H, I]), (p.GdipCreatePath, I, [I, PH]), (p.GdipDeletePath, I, [H]),
        (p.GdipAddPathArc, I, [H, F, F, F, F, F, F]), (p.GdipClosePathFigure, I, [H]), (p.GdipFillPath, I, [H, H, H]), (p.GdipDrawPath, I, [H, H, H]), (p.GdipFillEllipse, I, [H, H, F, F, F, F]),
        (p.GdipDrawEllipse, I, [H, H, F, F, F, F]), (p.GdipFillPolygon2, I, [H, H, H, I]), (p.GdipDrawLine, I, [H, H, F, F, F, F]), (p.GdipDrawArc, I, [H, H, F, F, F, F, F, F]),
        (p.GdipCreateFontFamilyFromName, I, [w.LPCWSTR, H, PH]), (p.GdipCreateFont, I, [H, F, I, I, PH]), (p.GdipStringFormatGetGenericTypographic, I, [PH]), (p.GdipCloneStringFormat, I, [H, PH]),
        (p.GdipSetStringFormatAlign, I, [H, I]), (p.GdipSetStringFormatFlags, I, [H, I]), (p.GdipDrawString, I, [H, w.LPCWSTR, I, H, H, H, H]), (p.GdipMeasureString, I, [H, w.LPCWSTR, I, H, H, H, H, H, H]),
        (p.GdipSaveImageToFile, I, [H, w.LPCWSTR, H, H]), (p.GdipDeleteGraphics, I, [H]), (p.GdipDisposeImage, I, [H]), (p.GdipFlush, I, [H, I]), (p.GdipDrawImageRectI, I, [H, H, I, I, I, I]),
        (g.CreateDIBSection, H, [H, H, w.UINT, PH, H, w.DWORD]), (g.CreateCompatibleDC, H, [H]), (g.SelectObject, H, [H, H]), (g.DeleteObject, w.BOOL, [H]), (g.DeleteDC, w.BOOL, [H]),
        (u.GetDC, H, [H]), (u.ReleaseDC, I, [H, H]), (u.DefWindowProcW, ctypes.c_ssize_t, [H, w.UINT, w.WPARAM, w.LPARAM]), (u.RegisterClassW, w.ATOM, [H]), (k.GetModuleHandleW, H, [w.LPCWSTR]),
        (u.CreateWindowExW, H, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, I, I, I, I, H, H, H, H]), (u.ShowWindow, w.BOOL, [H, I]), (u.SetWindowPos, w.BOOL, [H, H, I, I, I, I, w.UINT]), (u.DestroyWindow, w.BOOL, [H]),
        (u.UpdateLayeredWindow, w.BOOL, [H, H, H, H, H, H, w.DWORD, H, w.DWORD]), (u.PeekMessageW, w.BOOL, [H, H, w.UINT, w.UINT, w.UINT]), (u.DispatchMessageW, ctypes.c_ssize_t, [H])):
    f.restype, f.argtypes = r, a

_pret, _polices, _formats = [], {}, {}


def prepare():
    "A appeler une fois, avant d'ouvrir une fenetre."
    u.SetProcessDPIAware()


def _ouvre():
    if not _pret:
        j = ctypes.c_size_t()
        if p.GdiplusStartup(ctypes.byref(j), (N * 6)(1), None):
            raise OSError('GDI+ indisponible')
        _pret.append(j)


def neuf(fonction, *a):
    x = H()
    e = fonction(*a, ctypes.byref(x))
    if e:
        raise OSError(f'{fonction.__name__} : erreur {e}')
    return x


def argb(c):
    "'rrggbb', ou ('rrggbb', opacite de 0 a 1)."
    c, a = c if isinstance(c, tuple) else (c, 1)
    return round(255 * a) << 24 | int(c, 16)


def police(nom, taille):
    "nom : une police de Windows ; Segoe UI si elle manque."
    q = (nom, round(taille * 4))
    if q not in _polices:
        _ouvre()
        f = H()
        if p.GdipCreateFontFamilyFromName(nom, None, ctypes.byref(f)):
            f = neuf(p.GdipCreateFontFamilyFromName, 'Segoe UI', None)
        _polices[q] = neuf(p.GdipCreateFont, f, taille, 0, 2)
    return _polices[q]


def _format(align):
    if align not in _formats:
        f = neuf(p.GdipCloneStringFormat, neuf(p.GdipStringFormatGetGenericTypographic))
        p.GdipSetStringFormatFlags(f, 0x800 | 0x4000)  # compte les espaces de fin, ne coupe pas les jambages
        p.GdipSetStringFormatAlign(f, align)
        _formats[align] = f
    return _formats[align]


class Toile:
    """Image transparente. Avec sec=True, rien n'est dessine : on mesure seulement (pour connaitre la hauteur avant de poser le fond)."""

    def __init__(self, large, haut):
        _ouvre()
        self.w, self.h, self.sec = int(large), int(haut), False
        b, bits = BMI(ctypes.sizeof(BMI), self.w, -self.h, 1, 32, 0), H()
        self.bmp = g.CreateDIBSection(None, ctypes.byref(b), 0, ctypes.byref(bits), None, 0)
        self.bits = bits
        self.image = neuf(p.GdipCreateBitmapFromScan0, self.w, self.h, 4 * self.w, 0xE200B, bits)
        self.g = neuf(p.GdipGetImageGraphicsContext, self.image)
        p.GdipSetSmoothingMode(self.g, 4)
        p.GdipSetPixelOffsetMode(self.g, 4)
        p.GdipSetTextRenderingHint(self.g, 3)
        self.efface()

    def efface(self):
        p.GdipGraphicsClear(self.g, 0)

    def _peint(self, fond, bord, ep, remplir, tracer):
        if self.sec:
            return
        if fond:
            b = neuf(p.GdipCreateSolidFill, argb(fond))
            remplir(b)
            p.GdipDeleteBrush(b)
        if bord:
            s = neuf(p.GdipCreatePen1, argb(bord), ep, 2)
            p.GdipSetPenLineCap197819(s, 2, 2, 0)
            p.GdipSetPenLineJoin(s, 2)
            tracer(s)
            p.GdipDeletePen(s)

    def boite(self, x, y, l, h, r, fond=None, bord=None, ep=1):
        r = max(.5, min(r, l / 2, h / 2))
        c = neuf(p.GdipCreatePath, 0)
        for a, b, d in ((x, y, 180), (x + l - 2 * r, y, 270), (x + l - 2 * r, y + h - 2 * r, 0), (x, y + h - 2 * r, 90)):
            p.GdipAddPathArc(c, a, b, 2 * r, 2 * r, d, 90)
        p.GdipClosePathFigure(c)
        self._peint(fond, bord, ep, lambda b: p.GdipFillPath(self.g, b, c), lambda s: p.GdipDrawPath(self.g, s, c))
        p.GdipDeletePath(c)

    def cercle(self, x, y, r, fond=None, bord=None, ep=1):
        q = (x - r, y - r, 2 * r, 2 * r)
        self._peint(fond, bord, ep, lambda b: p.GdipFillEllipse(self.g, b, *q), lambda s: p.GdipDrawEllipse(self.g, s, *q))

    def ellipse(self, x, y, rx, ry, fond=None, bord=None, ep=1):
        q = (x - rx, y - ry, 2 * rx, 2 * ry)
        self._peint(fond, bord, ep, lambda b: p.GdipFillEllipse(self.g, b, *q), lambda s: p.GdipDrawEllipse(self.g, s, *q))

    def arc(self, x, y, r, debut, angle, bord, ep):
        self._peint(None, bord, ep, None, lambda s: p.GdipDrawArc(self.g, s, x - r, y - r, 2 * r, 2 * r, debut, angle))

    def poly(self, points, fond):
        q = (F * (2 * len(points)))(*[v for a in points for v in a])
        self._peint(fond, None, 0, lambda b: p.GdipFillPolygon2(self.g, b, q, len(points)), None)

    def ligne(self, x1, y1, x2, y2, bord, ep=1):
        self._peint(None, bord, ep, None, lambda s: p.GdipDrawLine(self.g, s, x1, y1, x2, y2))

    def trace(self, lignes, bord, ep=1):
        "Lignes brisees peintes d'un seul coup : leurs croisements ne foncent pas."
        c = neuf(p.GdipCreatePath, 0)
        for L in lignes:
            p.GdipStartPathFigure(c)
            p.GdipAddPathLine2(c, (F * (2 * len(L)))(*[v for a in L for v in a]), len(L))
        self._peint(None, bord, ep, None, lambda s: p.GdipDrawPath(self.g, s, c))
        p.GdipDeletePath(c)

    def mesure(self, t, pol, large=4000):
        r, b = RECTF(0, 0, large, 4000), RECTF()
        p.GdipMeasureString(self.g, t, -1, pol, ctypes.byref(r), _format(0), ctypes.byref(b), None, None)
        return b.w, b.h

    def texte(self, x, y, t, pol, couleur, large=None, align=0):
        "align : 0 a gauche, 1 centre, 2 a droite (x est alors le bord droit, ou le milieu). Renvoie (largeur, hauteur)."
        L, haut = self.mesure(t, pol, large or 4000)
        if not self.sec:
            l = (large or L) + 2
            r = RECTF(x - (0 if not align else l / 2 if align == 1 else l), y, l, haut + 2)
            b = neuf(p.GdipCreateSolidFill, argb(couleur))
            p.GdipDrawString(self.g, t, -1, pol, ctypes.byref(r), _format(align), b)
            p.GdipDeleteBrush(b)
        return L, haut

    def pose(self, autre, x, y):
        "Dessine une autre toile par-dessus celle-ci."
        p.GdipFlush(autre.g, 1)
        p.GdipDrawImageRectI(self.g, autre.image, int(x), int(y), autre.w, autre.h)

    def png(self, sortie):
        p.GdipFlush(self.g, 1)
        if p.GdipSaveImageToFile(self.image, str(sortie), PNG, None):
            raise OSError('image non ecrite')

    def ferme(self):
        if self.bmp:
            p.GdipDeleteGraphics(self.g)
            p.GdipDisposeImage(self.image)
            g.DeleteObject(self.bmp)
            self.bmp = None


_proc = PROC(lambda h, m, a, b: u.DefWindowProcW(h, m, a, b))


class Fenetre:
    def __init__(self):
        if 'classe' not in Fenetre.__dict__:
            Fenetre.classe = CLASSE(0, _proc, 0, 0, k.GetModuleHandleW(None), None, None, None, None, 'ClaudiaAffichage')
            u.RegisterClassW(ctypes.byref(Fenetre.classe))
        # superposee, traversee par les clics, absente de la barre des taches, jamais activee, toujours devant
        self.h = u.CreateWindowExW(0x80000 | 0x20 | 0x80 | 0x8000000 | 0x8, 'ClaudiaAffichage', 'Claudia', 0x80000000, 0, 0, 1, 1, None, None, Fenetre.classe.inst, None)
        if not self.h:
            raise OSError('fenetre refusee')
        self.vue, self.dernier = False, None

    def montre(self, t, x, y, large=None, haut=None, alpha=1.0, neuve=True):
        "Pose l'image a l'ecran. neuve=False : le dessin n'a pas change, on ne fait rien si la place non plus."
        q = (int(x), int(y), int(large or t.w), int(haut or t.h), round(255 * alpha))
        if neuve or q != self.dernier:
            p.GdipFlush(t.g, 1)
            ecran = u.GetDC(None)
            dc = g.CreateCompatibleDC(ecran)
            avant = g.SelectObject(dc, t.bmp)
            u.UpdateLayeredWindow(self.h, ecran, ctypes.byref(w.POINT(*q[:2])), ctypes.byref(w.SIZE(*q[2:4])), dc, ctypes.byref(w.POINT(0, 0)), 0, ctypes.byref(MELANGE(0, 0, q[4], 1)), 2)
            g.SelectObject(dc, avant)
            g.DeleteDC(dc)
            u.ReleaseDC(None, ecran)
            self.dernier = q
        if not self.vue:
            u.ShowWindow(self.h, 4)
            u.SetWindowPos(self.h, H(-1), 0, 0, 0, 0, 0x13)
            self.vue = True

    def cache(self):
        if self.vue:
            u.ShowWindow(self.h, 0)
            self.vue = False


def messages():
    "A appeler souvent : Windows considere sinon que le programme ne repond plus."
    m = w.MSG()
    while u.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
        u.DispatchMessageW(ctypes.byref(m))

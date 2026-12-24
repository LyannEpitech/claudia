"""Linux : le serveur X11 (ou Xwayland), par ctypes : touche « parler » et taille de l'ecran. Aucune touche n'est jamais envoyee."""
import ctypes
import re
import subprocess
import threading

I, U, L, P = ctypes.c_int, ctypes.c_uint, ctypes.c_ulong, ctypes.c_void_p
VERROU = threading.RLock()  # une seule connexion, partagee entre les fils
_etat = {}


@ctypes.CFUNCTYPE(I, P, P)
def _erreur(d, e):
    "Une fenetre qui disparait entre deux appels ne doit pas arreter Claudia (c'est ce que fait Xlib d'origine)."
    _etat['erreur'] = True
    return 0


def _charge():
    x = ctypes.CDLL('libX11.so.6')
    for f, r, a in ((x.XOpenDisplay, P, [ctypes.c_char_p]), (x.XDefaultRootWindow, L, [P]), (x.XFlush, I, [P]), (x.XQueryKeymap, I, [P, P]), (x.XGetGeometry, I, [P, L, P, P, P, P, P, P, P])):
        f.restype, f.argtypes = r, a
    x.XInitThreads()
    x.XSetErrorHandler(_erreur)
    return x


def connexion():
    "(Xlib, None, serveur), ou None sans serveur X."
    with VERROU:
        if 'x' not in _etat:
            try:
                x = _charge()
                d = x.XOpenDisplay(None)
                _etat['x'] = (x, None, d) if d else None
            except OSError:
                _etat['x'] = None
        return _etat['x']


def touche_enfoncee(code):
    c = connexion()
    if not c:
        return False
    b = (ctypes.c_ubyte * 32)()
    with VERROU:
        c[0].XQueryKeymap(c[2], b)
    return bool(b[code >> 3 & 31] >> (code & 7) & 1)


def ecran(place=()):
    "(x, y, largeur, hauteur) de l'ecran pose a cette place, sinon de l'ecran principal, ou None."
    c = connexion()
    if not c:
        return None
    try:
        t = subprocess.run(['xrandr', '--query'], capture_output=True, text=True, timeout=3).stdout
        for m in re.finditer(r' connected (?:primary )?(\d+)x(\d+)\+(\d+)\+(\d+)', t):
            l, h, x, y = map(int, m.groups())
            if [x, y] == list(place):
                return x, y, l, h
        m = re.search(r' connected primary (\d+)x(\d+)\+(\d+)\+(\d+)', t) or re.search(r' connected (\d+)x(\d+)\+(\d+)\+(\d+)', t)
        if m:
            l, h, x, y = map(int, m.groups())
            return x, y, l, h
    except (OSError, subprocess.TimeoutExpired):
        pass
    x, _, d = c
    r, a, b, l, h, ep, prof = L(), I(), I(), U(), U(), U(), U()
    with VERROU:
        x.XGetGeometry(d, x.XDefaultRootWindow(d), *map(ctypes.byref, (r, a, b, l, h, ep, prof)))
    return 0, 0, l.value, h.value

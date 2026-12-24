"""L'oeil de Claudia sous Windows : copie l'ecran principal quand le coeur la demande. Rien d'autre que Windows (GDI), rien sur le disque sauf le temps d'ecrire l'image."""
import base64
import ctypes
import os
import tempfile

from claudia.affichage import toile_windows as t

u, g, H, I = t.u, t.g, ctypes.c_void_p, ctypes.c_int
g.StretchBlt.argtypes = [H, I, I, I, I, H, I, I, I, I, ctypes.c_uint32]
g.SetStretchBltMode.argtypes = [H, I]


def _copie(zone, l, h):
    "Toile de l x h pixels, remplie avec ce morceau d'ecran (en pixels)."
    T = t.Toile(l, h)
    ecran = u.GetDC(None)
    dc = g.CreateCompatibleDC(ecran)
    avant = g.SelectObject(dc, T.bmp)
    g.SetStretchBltMode(dc, 4)
    g.StretchBlt(dc, 0, 0, l, h, ecran, *zone, 0x40CC0020)
    g.SelectObject(dc, avant)
    g.DeleteDC(dc)
    u.ReleaseDC(None, ecran)
    b = (ctypes.c_ubyte * (4 * l * h)).from_address(T.bits.value)
    b[3::4] = b'\xff' * (l * h)  # Windows laisse la transparence a zero
    return T, b


def ecran():
    t.prepare()
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def pixels(zone):
    L, H_ = ecran()
    x0, y0, x1, y1 = zone or (0, 0, 1, 1)
    x, y = max(0, min(L - 8, round(x0 * L))), max(0, min(H_ - 8, round(y0 * H_)))
    return (x, y, max(8, min(L - x, round((x1 - x0) * L))), max(8, min(H_ - y, round((y1 - y0) * H_)))), L, H_


def image(taille, zone=None, cote=1920, carres=4784):
    z, L, H_ = pixels(zone)
    l, h = z[2:]
    if zone and max(l, h) < 1000:
        e = min(4, 1000 / max(l, h))
        l, h = round(l * e), round(h * e)
    l, h = taille(l, h, cote, carres)
    T, _ = _copie(z, l, h)
    d, f = tempfile.mkstemp('.png')
    os.close(d)
    try:
        T.png(f)
        with open(f, 'rb') as x:
            b = x.read()
    finally:
        os.unlink(f)
        T.ferme()
    return {'b64': base64.b64encode(b).decode(), 'type': 'image/png', 'l': l, 'h': h, 'zone': [z[0] / L, z[1] / H_, (z[0] + z[2]) / L, (z[1] + z[3]) / H_], 'age': 0}


def empreinte(zones):
    L = []
    for z in zones:
        T, b = _copie(pixels(z)[0], 12, 12)
        L.append(base64.b64encode(bytes(v for i, v in enumerate(b) if i % 4 != 3)).decode())
        T.ferme()
    return {'L': L}

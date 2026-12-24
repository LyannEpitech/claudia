"""L'oeil de Claudia sous Linux : garde en memoire la derniere image de l'ecran, et la donne quand le coeur la demande (claudia.regard).

Programme a part, lance avec le Python du systeme : il lui faut GStreamer et PyGObject, presents avec GNOME et KDE.
Sous Wayland, l'image vient du partage d'ecran du bureau : c'est lui qui demande l'accord de la personne et affiche son voyant. Sous X11, elle vient du serveur X.
Rien n'est ecrit sur le disque. Une ligne JSON par demande sur l'entree, une par reponse sur la sortie ; il s'arrete quand l'entree se ferme."""
import base64
import json
import os
import sys
import threading
import time
from collections import deque

IMAGES_S, MEMOIRE = 10, 30  # images par seconde au plus ; secondes gardees quand la memoire est demandee
PORTAIL, CHEMIN, ECRAN = 'org.freedesktop.portal.Desktop', '/org/freedesktop/portal/desktop', 'org.freedesktop.portal.ScreenCast'
_sortie = threading.Lock()


def dit(**d):
    with _sortie:
        sys.stdout.write(json.dumps(d) + '\n')
        sys.stdout.flush()


try:
    import gi
    gi.require_version('Gst', '1.0')
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf, Gio, GLib, Gst
except (ImportError, ValueError) as x:
    dit(erreur='absent', detail=str(x))
    sys.exit(0)


def taille(l, h, cote, carres):
    "Plus grande taille qui tient dans les limites de Claude (grand cote, et carres de 28 pixels), sans agrandir au-dela de cote."
    e = min(1, cote / max(l, h))
    while -(-round(l * e) // 28) * -(-round(h * e) // 28) > carres:
        e *= .98
    return max(1, round(l * e)), max(1, round(h * e))


def jpeg(p, qualite=88):
    ok, b = p.save_to_bufferv('jpeg', ['quality'], [str(qualite)])
    if not ok:
        raise OSError('image non ecrite')
    return b


class Oeil:
    def __init__(self, memoire):
        self.verrou, self.image, self.t, self.n = threading.Condition(), None, 0, 0
        self.passe, self.mini = deque() if memoire else None, None

    # --- images
    def recoit(self, puits):
        s = puits.emit('pull-sample')
        c, b = s.get_caps().get_structure(0), s.get_buffer()
        l, h = c.get_int('width')[1], c.get_int('height')[1]
        d = b.extract_dup(0, b.get_size())
        with self.verrou:
            self.image, self.t, self.n = (GLib.Bytes.new(d), l, h, len(d) // h), time.time(), self.n + 1
            self.verrou.notify_all()
        if self.passe is not None:
            self.garde()
        return Gst.FlowReturn.OK

    def pixels(self):
        with self.verrou:
            if not self.verrou.wait_for(lambda: self.image, 5):
                raise OSError("aucune image de l'ecran")
            d, l, h, pas = self.image
        return GdkPixbuf.Pixbuf.new_from_bytes(d, GdkPixbuf.Colorspace.RGB, False, 8, l, h, pas)

    def garde(self):
        "Memoire des dernieres secondes : une image reduite a chaque vrai changement."
        p, t = self.pixels(), time.time()
        m = p.scale_simple(48, 30, GdkPixbuf.InterpType.BILINEAR).get_pixels()
        ecart = 255 if self.mini is None else max(abs(a - b) for a, b in zip(m[::2], self.mini[::2]))
        if ecart >= 10:
            self.mini = m
            l, h = taille(p.get_width(), p.get_height(), 1000, 10 ** 6)
            self.passe.append((t, ecart, jpeg(p.scale_simple(l, h, GdkPixbuf.InterpType.BILINEAR), 75), l, h))
        while self.passe and t - self.passe[0][0] > MEMOIRE:
            self.passe.popleft()

    def decoupe(self, zone):
        "Morceau d'ecran ; zone en fractions de l'ecran."
        p = self.pixels()
        L, H = p.get_width(), p.get_height()
        x0, y0, x1, y1 = zone or (0, 0, 1, 1)
        x, y = max(0, min(L - 8, round(x0 * L))), max(0, min(H - 8, round(y0 * H)))
        l, h = max(8, min(L - x, round((x1 - x0) * L))), max(8, min(H - y, round((y1 - y0) * H)))
        return p.new_subpixbuf(x, y, l, h), [x / L, y / H, (x + l) / L, (y + h) / H]

    def f_image(self, zone=None, cote=1920, carres=4784):
        p, z = self.decoupe(zone)
        l, h = p.get_width(), p.get_height()
        if zone and max(l, h) < 1000:  # petit morceau : agrandi, Claude lit et vise mieux
            e = min(4, 1000 / max(l, h))
            l, h = round(l * e), round(h * e)
        l, h = taille(l, h, cote, carres)
        if (l, h) != (p.get_width(), p.get_height()):
            p = p.scale_simple(l, h, GdkPixbuf.InterpType.BILINEAR)
        return {'b64': base64.b64encode(jpeg(p)).decode(), 'l': l, 'h': h, 'zone': z, 'age': round(time.time() - self.t, 2)}

    def f_passe(self, secondes=MEMOIRE, n=6):
        "Les images ou le plus de choses ont change, dans l'ordre."
        t = time.time()
        L = [x for x in list(self.passe or ()) if t - x[0] <= secondes]
        # un choix par tranche de temps : sans cela, une seule animation prendrait toutes les places
        T = {}
        for x in L:
            k = int((t - x[0]) * n / secondes)
            if k not in T or x[1] > T[k][1]:
                T[k] = x
        return {'L': [{'il_y_a': round(t - x[0], 1), 'b64': base64.b64encode(x[2]).decode(), 'l': x[3], 'h': x[4]} for x in sorted(T.values())]}

    def f_empreinte(self, zones):
        "De quoi savoir si ce qui est sous un dessin a change."
        return {'L': [base64.b64encode(self.decoupe(z)[0].scale_simple(12, 12, GdkPixbuf.InterpType.BILINEAR).get_pixels()).decode() for z in zones]}

    def ecoute(self, boucle):
        for ligne in sys.stdin:
            d = json.loads(ligne)
            i = d.pop('id')
            try:
                dit(id=i, r=getattr(self, 'f_' + d.pop('quoi'))(**d))
            except Exception as x:
                dit(id=i, erreur=str(x)[:300])
        boucle.quit()

    # --- sources
    def branche(self, source, x11=False):
        # 10 images par seconde au plus : le bureau n'envoie une image que si l'ecran a change
        limite = f'video/x-raw,framerate={IMAGES_S}/1' if x11 else f'video/x-raw,max-framerate={IMAGES_S}/1'
        self.tuyau = Gst.parse_launch(f'{source} ! {limite} ! queue leaky=downstream max-size-buffers=1 ! videoconvert n-threads=2 ! video/x-raw,format=RGB ! appsink name=puits emit-signals=true max-buffers=1 drop=true sync=false')
        self.tuyau.get_by_name('puits').connect('new-sample', self.recoit)
        b = self.tuyau.get_bus()
        b.add_signal_watch()
        b.connect('message::error', lambda _, m: (dit(erreur='flux', detail=str(m.parse_error()[0])), os._exit(0)))
        b.connect('message::eos', lambda *_: os._exit(0))
        self.tuyau.set_state(Gst.State.PLAYING)


class Portail:
    "Partage d'ecran demande au bureau. Le jeton rendu evite de reposer la question la fois suivante."

    def __init__(self, oeil, jeton):
        self.oeil, self.jeton, self.n = oeil, jeton, 0
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.nom = self.bus.get_unique_name()[1:].replace('.', '_')
        self.demande('CreateSession', '(a{sv})', (), {'session_handle_token': GLib.Variant('s', f'claudia{os.getpid()}')}, self.sources)

    def demande(self, methode, types, args, options, suite):
        self.n += 1
        jeton = f'claudia{os.getpid()}_{self.n}'

        def reponse(_b, _s, _c, _i, _m, v):
            self.bus.signal_unsubscribe(abonne)
            code, r = v.unpack()
            if code:
                dit(erreur='refus')
                os._exit(0)
            suite(r)
        abonne = self.bus.signal_subscribe(PORTAIL, 'org.freedesktop.portal.Request', 'Response', f'{CHEMIN}/request/{self.nom}/{jeton}', None, 0, reponse)
        self.bus.call_sync(PORTAIL, CHEMIN, ECRAN, methode, GLib.Variant(types, (*args, {**options, 'handle_token': GLib.Variant('s', jeton)})), None, 0, 20000, None)

    def sources(self, r):
        self.session = r['session_handle']
        self.bus.signal_subscribe(PORTAIL, 'org.freedesktop.portal.Session', 'Closed', self.session, None, 0, lambda *_: (dit(erreur='ferme'), os._exit(0)))
        o = {'types': GLib.Variant('u', 1), 'multiple': GLib.Variant('b', False), 'cursor_mode': GLib.Variant('u', 2), 'persist_mode': GLib.Variant('u', 2)}
        if self.jeton:
            o['restore_token'] = GLib.Variant('s', self.jeton)
        self.demande('SelectSources', '(oa{sv})', (self.session,), o, lambda _: self.demande('Start', '(osa{sv})', (self.session, ''), {}, self.ouvre))

    def ouvre(self, r):
        noeud, p = r['streams'][0]
        v, fds = self.bus.call_with_unix_fd_list_sync(PORTAIL, CHEMIN, ECRAN, 'OpenPipeWireRemote', GLib.Variant('(oa{sv})', (self.session, {})), GLib.VariantType('(h)'), 0, 10000, None, None)
        self.oeil.branche(f'pipewiresrc fd={fds.get(v.unpack()[0])} path={noeud} always-copy=true do-timestamp=true')
        dit(pret=True, jeton=r.get('restore_token'), place=list(p.get('position') or ()))


def main():
    r = json.loads(sys.stdin.readline())
    Gst.init(None)
    boucle, oeil = GLib.MainLoop(), Oeil(r.get('memoire'))
    try:
        if r.get('x11'):
            oeil.branche('ximagesrc use-damage=false show-pointer=true', x11=True)
            oeil.pixels()
            dit(pret=True)
        else:
            oeil.portail = Portail(oeil, r.get('jeton'))  # a garder : sans sa connexion, le bureau arrete le partage
    except (GLib.Error, OSError) as x:
        dit(erreur='portail', detail=str(x)[:300])
        return
    threading.Thread(target=oeil.ecoute, args=(boucle,), daemon=True).start()
    boucle.run()


if __name__ == '__main__':
    main()

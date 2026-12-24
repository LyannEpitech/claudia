"""La fenetre de Claudia sous Linux : GTK et WebKit du bureau. Une seule a la fois ; la rouvrir la ramene devant.

    /usr/bin/python3 -Es fenetre.py [--essai | --devant] [page]

Lancee avec le Python du systeme, seul a connaitre « gi ». CLAUDIA_INFOS dit ou lire l'adresse et la cle du coeur."""
import json
import os
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('WebKit2', '4.1')
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2  # noqa: E402

if '--essai' in sys.argv:  # la fenetre est-elle possible ici ?
    raise SystemExit(0 if Gtk.init_check()[0] else 1)

INFOS = os.environ['CLAUDIA_INFOS']
Z = Gdk.ModifierType


class App(Gtk.Application):
    def __init__(self, page):
        super().__init__(application_id='io.github.lyannepitech.claudia')
        self.f = self.v = None
        self.page = page
        self.adresse, self.perdue = '', False
        a = Gio.SimpleAction.new('va', GLib.VariantType('s'))
        a.connect('activate', lambda _, x: self.va(x.get_string()))
        self.add_action(a)

    def do_activate(self):
        self.va(self.page)

    def va(self, page):
        neuve = not self.f
        if neuve:
            self.ouvre()
        with open(INFOS, encoding='utf8') as g:
            i = json.load(g)
        local = f"http://127.0.0.1:{i['port']}/"
        u = f"{local}?cle={i['cle']}&vue={page}"
        if neuve or self.perdue or u.split('&vue=')[0] != self.adresse:
            self.adresse, self.local, self.perdue = u.split('&vue=')[0], local, False
            self.v.load_uri(u)
        elif page:
            self.v.load_uri(f'{local}#{page}')
        self.f.present()

    def theme(self):
        "La page suit le mode clair ou sombre du bureau, comme dans un navigateur."
        n = 'org.gnome.desktop.interface'
        s = Gio.SettingsSchemaSource.get_default()
        s = s and s.lookup(n, True)
        if s and s.has_key('color-scheme'):
            self.bureau = b = Gio.Settings.new(n)
            regle = lambda *a: Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', b.get_string('color-scheme') == 'prefer-dark')
            b.connect('changed::color-scheme', regle)
            regle()

    def ouvre(self):
        self.theme()
        self.f = f = Gtk.ApplicationWindow(application=self, title='Claudia', default_width=1320, default_height=860)
        f.set_icon_from_file(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'page', 'icone.svg'))
        self.v = v = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
        v.connect('decide-policy', self.decide)
        v.connect('notify::title', lambda *a: f.set_title(v.get_title() or 'Claudia'))
        v.connect('load-failed', self.echoue)
        v.connect('web-process-terminated', lambda *a: self.echoue())
        v.connect('context-menu', self.menu)
        f.connect('key-press-event', self.touche)
        f.add(v)
        f.show_all()

    def echoue(self, *a):
        self.perdue = True  # rouvrir Claudia, ou F5, repart de l'adresse complete
        return False

    def decide(self, vue, d, genre):
        "Un lien exterieur s'ouvre dans le navigateur de la personne, pas ici."
        if genre in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            u = d.get_navigation_action().get_request().get_uri()
            if not u.startswith(self.local):
                d.ignore()
                if u.startswith(('http://', 'https://')):
                    Gio.AppInfo.launch_default_for_uri(u, None)
                return True
        return False

    def menu(self, vue, m, *a):
        "Clic droit : copier et coller, sans « Recharger » ni « Precedent »."
        A = WebKit2.ContextMenuAction
        for x in list(m.get_items()):
            if x.get_stock_action() in (A.GO_BACK, A.GO_FORWARD, A.STOP, A.RELOAD, A.OPEN_LINK_IN_NEW_WINDOW, A.DOWNLOAD_LINK_TO_DISK, A.OPEN_IMAGE_IN_NEW_WINDOW, A.DOWNLOAD_IMAGE_TO_DISK):
                m.remove(x)
        return not m.get_n_items()

    def touche(self, f, e):
        ctrl, n = e.state & Z.CONTROL_MASK, Gdk.keyval_name(e.keyval)
        if n == 'F5' or ctrl and n == 'r':
            if self.perdue:
                self.va('')
            else:
                self.v.reload()
        elif ctrl and n in ('w', 'q'):
            f.close()
        elif ctrl and n in ('plus', 'equal', 'KP_Add', 'minus', 'KP_Subtract', '0', 'agrave', 'KP_0'):
            z = self.v.get_zoom_level()
            self.v.set_zoom_level(min(3, z * 1.1) if n in ('plus', 'equal', 'KP_Add') else max(.4, z / 1.1) if n in ('minus', 'KP_Subtract') else 1)
        else:
            return False
        return True


GLib.set_prgname('claudia-assistante')  # rattache la fenetre a l'icone du menu
GLib.set_application_name('Claudia')
app = App(next((x for x in sys.argv[1:] if not x.startswith('--')), ''))
app.register(None)
if app.get_is_remote():
    app.activate_action('va', GLib.Variant('s', app.page))
    Gio.bus_get_sync(Gio.BusType.SESSION, None).flush_sync(None)
elif '--devant' not in sys.argv:  # --devant : ramene la fenetre s'il y en a une, sans en ouvrir
    app.run(None)

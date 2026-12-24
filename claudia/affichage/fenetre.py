"""La fenetre du dashboard sous Linux quand aucun navigateur de type Chrome n'est installe : GTK et WebKit du bureau.

Lancee avec le Python du systeme, seul a connaitre « gi ». L'adresse, qui contient la cle locale, passe par l'environnement."""
import os
import sys

import gi

gi.require_version('Gtk', '3.0')
gi.require_version('WebKit2', '4.1')
if '--essai' in sys.argv:  # la fenetre est-elle possible ici ?
    raise SystemExit
from gi.repository import Gio, GLib, Gtk, WebKit2  # noqa: E402

url = os.environ.pop('CLAUDIA_URL')
local = url.split('/?')[0] + '/'
GLib.set_prgname('claudia-assistante')  # rattache la fenetre a l'icone du menu
GLib.set_application_name('Claudia')


def decide(vue, d, genre):
    "Un lien exterieur s'ouvre dans le navigateur de la personne, pas ici."
    if genre in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
        u = d.get_navigation_action().get_request().get_uri()
        if not u.startswith(local):
            d.ignore()
            if u.startswith(('http://', 'https://')):
                Gio.AppInfo.launch_default_for_uri(u, None)
            return True
    return False


f = Gtk.Window(title='Claudia', default_width=1320, default_height=860)
f.set_icon_from_file(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'page', 'icone.svg'))
v = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
v.connect('decide-policy', decide)
v.connect('notify::title', lambda *a: f.set_title(v.get_title() or 'Claudia'))
v.connect('close', lambda *a: f.close())
v.load_uri(url)
f.add(v)
f.connect('destroy', Gtk.main_quit)
f.show_all()
Gtk.main()

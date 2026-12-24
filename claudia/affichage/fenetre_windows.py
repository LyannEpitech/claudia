"""La fenetre de Claudia sous Windows : une fenetre ordinaire et WebView2, le moteur web de Windows. Une seule a la fois.

    pythonw -m claudia.affichage.fenetre_windows [page]

WebView2 parle COM : des tables de fonctions, dont les numeros viennent de WebView2.h (Microsoft). WebView2Loader.dll est livre avec l'app installee."""
import ctypes
import os
import sys
import uuid
from ctypes import wintypes as w

from claudia import client, config

H, I, L = ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t
CHARGEUR = config.RACINE / 'claudia' / 'affichage' / 'WebView2Loader.dll'
ICONE = config.RACINE / 'claudia' / 'affichage' / 'claudia.ico'
CLASSE, MUTEX = 'ClaudiaFenetre', 'Local\\ClaudiaFenetre'
WM_DESTROY, WM_MOVE, WM_SIZE, WM_SETFOCUS, WM_CLOSE, WM_COPYDATA, WM_SETICON, WM_DPICHANGED = 2, 3, 5, 7, 0x10, 0x4A, 0x80, 0x2E0
PROC = ctypes.WINFUNCTYPE(L, H, w.UINT, w.WPARAM, w.LPARAM)
u, k, o, d = ctypes.WinDLL('user32'), ctypes.WinDLL('kernel32', use_last_error=True), ctypes.OleDLL('ole32'), ctypes.WinDLL('dwmapi')


class CLASSEW(ctypes.Structure):
    _fields_ = [('style', w.UINT), ('proc', PROC), ('a', I), ('b', I), ('inst', H), ('icone', H), ('curseur', H), ('fond', H), ('menu', w.LPCWSTR), ('nom', w.LPCWSTR)]


class COPIE(ctypes.Structure):
    _fields_ = [('n', ctypes.c_size_t), ('taille', w.DWORD), ('p', H)]


for f, r, a in ((u.DefWindowProcW, L, [H, w.UINT, w.WPARAM, w.LPARAM]), (u.RegisterClassW, w.ATOM, [H]), (u.CreateWindowExW, H, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, I, I, I, I, H, H, H, H]),
                (u.ShowWindow, w.BOOL, [H, I]), (u.IsIconic, w.BOOL, [H]), (u.SetForegroundWindow, w.BOOL, [H]), (u.FindWindowW, H, [w.LPCWSTR, w.LPCWSTR]), (u.SendMessageW, L, [H, w.UINT, w.WPARAM, w.LPARAM]),
                (u.SendMessageTimeoutW, L, [H, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, H]), (u.GetClientRect, w.BOOL, [H, H]), (u.SetWindowTextW, w.BOOL, [H, w.LPCWSTR]), (u.SetWindowPos, w.BOOL, [H, H, I, I, I, I, w.UINT]),
                (u.LoadImageW, H, [H, w.LPCWSTR, w.UINT, I, I, w.UINT]), (u.LoadCursorW, H, [H, H]), (u.GetMessageW, I, [H, H, w.UINT, w.UINT]), (u.DispatchMessageW, L, [H]), (u.TranslateMessage, w.BOOL, [H]),
                (u.PostQuitMessage, None, [I]), (u.DestroyWindow, w.BOOL, [H]), (u.SetProcessDpiAwarenessContext, w.BOOL, [H]), (u.GetDpiForSystem, w.UINT, []), (k.CreateMutexW, H, [H, w.BOOL, w.LPCWSTR]), (k.GetModuleHandleW, H, [w.LPCWSTR]),
                (o.CoInitializeEx, ctypes.HRESULT, [H, w.DWORD]), (o.CoTaskMemFree, None, [H]), (d.DwmSetWindowAttribute, ctypes.c_long, [H, w.DWORD, H, w.DWORD])):
    f.restype, f.argtypes = r, a


# --- COM
def appelle(objet, numero, types=(), *a):
    "Fonction numero d'un objet COM. Une erreur leve OSError."
    table = ctypes.cast(ctypes.cast(objet, ctypes.POINTER(H))[0], ctypes.POINTER(H))
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, H, *types)(table[numero])(objet, *a)


def lis(objet, numero):
    "Une fonction qui rend un pointeur."
    x = H()
    appelle(objet, numero, (H,), ctypes.byref(x))
    return x


def texte(objet, numero):
    x = lis(objet, numero)
    try:
        return ctypes.wstring_at(x) if x else ''
    finally:
        o.CoTaskMemFree(x)


NOS_TYPES = {uuid.UUID(x) for x in (  # IUnknown, puis nos rappels : creations, navigation, arrivee, arret, nouvelle fenetre, titre
    '00000000-0000-0000-c000-000000000046', '4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d', '6c4819f3-c9b7-4260-8127-c9f5bde7f68c', '9adbe429-f36d-432b-9ddc-f8881fbd76e3', 'd33a35bf-1c49-4f98-93ab-006e0533fe1c', '79e0aea4-990b-42d9-aa1d-0fcc2e5bc7f1', 'd4c185fe-c81c-4989-97af-2d3fa7ab5651', 'f5f2b923-953e-4042-9f95-f3a118e1afd4')}
_gardes = []  # Windows garde l'adresse de nos objets : Python ne doit pas les liberer


def rappel(f, fini=False):
    "Un objet COM qui appelle f(argument). fini : rappel de fin de creation, f(code, objet) ; sinon un evenement, f(objet, arguments)."
    RIEN = ctypes.WINFUNCTYPE(ctypes.c_ulong, H)

    def demande(moi, iid, sortie):
        if not sortie:
            return -2147467261  # E_POINTER
        if uuid.UUID(bytes_le=ctypes.string_at(iid, 16)) not in NOS_TYPES:  # surtout pas IMarshal : on ne sait pas faire
            ctypes.cast(sortie, ctypes.POINTER(H))[0] = None
            return -2147467262  # E_NOINTERFACE
        ctypes.cast(sortie, ctypes.POINTER(H))[0] = moi
        return 0

    def invoque(moi, x, y):
        try:
            f(x, y)
        except Exception as e:
            journal(f'erreur fenetre : {e!r}')
        return 0
    F = [ctypes.WINFUNCTYPE(ctypes.c_long, H, H, H)(demande), RIEN(lambda moi: 2), RIEN(lambda moi: 1), ctypes.WINFUNCTYPE(ctypes.c_long, H, ctypes.c_long if fini else H, H)(invoque)]
    table = (H * 4)(*(ctypes.cast(x, H).value for x in F))
    x = (H * 1)(ctypes.addressof(table))
    _gardes.append((F, table, x))
    return ctypes.cast(x, H)


journal = config.journal('fenetre')


def chargeur():
    c = ctypes.WinDLL(str(CHARGEUR))
    c.GetAvailableCoreWebView2BrowserVersionString.restype, c.GetAvailableCoreWebView2BrowserVersionString.argtypes = ctypes.c_long, [w.LPCWSTR, H]
    c.CreateCoreWebView2EnvironmentWithOptions.restype, c.CreateCoreWebView2EnvironmentWithOptions.argtypes = ctypes.c_long, [w.LPCWSTR, w.LPCWSTR, H, H]
    return c


def possible():
    "Vrai si le chargeur est livre et WebView2 installe (toujours sous Windows 11, presque toujours sous Windows 10)."
    try:
        v = H()
        e = chargeur().GetAvailableCoreWebView2BrowserVersionString(None, ctypes.byref(v))
        o.CoTaskMemFree(v)
        return e == 0 and bool(v)
    except OSError:
        return False


def devant(page=''):
    "Ramene la fenetre deja ouverte, sur cette page. Renvoie False s'il n'y en a pas."
    h = u.FindWindowW(CLASSE, None)
    if not h:
        return False
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    t = ctypes.create_string_buffer(page.encode('utf8'))
    c = COPIE(1, len(t.value), ctypes.cast(t, H))
    u.SendMessageTimeoutW(h, WM_COPYDATA, 0, ctypes.addressof(c), 2, 5000, None)
    return True


def theme_sombre():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as c:
            return int(not winreg.QueryValueEx(c, 'AppsUseLightTheme')[0])
    except OSError:
        return 0


def ferme():
    "Avant une mise a jour ou un retrait : ses fichiers doivent etre libres."
    import time
    h = u.FindWindowW(CLASSE, None)
    if h:
        u.SendMessageTimeoutW(h, WM_CLOSE, 0, 0, 2, 5000, None)
        fin = time.time() + 8
        while u.FindWindowW(CLASSE, None) and time.time() < fin:
            time.sleep(.1)
        time.sleep(1)  # le programme rend ses fichiers juste apres sa fenetre


class Fenetre:
    def __init__(self, page):
        self.page, self.vue, self.controle, self.adresse, self.perdue = page, None, None, '', False
        self.proc = PROC(self._message)
        inst = k.GetModuleHandleW(None)
        c = CLASSEW(proc=self.proc, inst=inst, curseur=u.LoadCursorW(None, H(32512)), nom=CLASSE)
        if not u.RegisterClassW(ctypes.byref(c)):
            raise OSError('classe refusee')
        z = (u.GetDpiForSystem() or 96) / 96
        self.h = u.CreateWindowExW(0, CLASSE, 'Claudia', 0x02CF0000, -2147483648, -2147483648, int(1320 * z), int(860 * z), None, None, inst, None)
        if not self.h:
            raise OSError('fenetre refusee')
        for quoi, t in ((0, 16), (1, 32)):
            u.SendMessageW(self.h, WM_SETICON, quoi, u.LoadImageW(None, str(ICONE), 1, int(t * z), int(t * z), 0x10) or 0)
        sombre = I(theme_sombre())
        d.DwmSetWindowAttribute(self.h, 20, ctypes.byref(sombre), 4)  # barre de titre
        u.ShowWindow(self.h, 1)
        e = chargeur().CreateCoreWebView2EnvironmentWithOptions(None, config.chemin('fenetre'), None, rappel(self._environnement, True))
        if e:
            raise OSError(f'WebView2 : {e & 0xffffffff:#x}')

    def _echec(self, code):
        journal(f'erreur WebView2 : {code & 0xffffffff:#x}')
        u.DestroyWindow(self.h)
        self.rate = True

    rate = False

    def _environnement(self, code, env):
        if code or not env:
            return self._echec(code)
        appelle(env, 1)  # le garder
        self.env = env
        appelle(env, 3, (H, H), self.h, rappel(self._controleur, True))

    def _controleur(self, code, c):
        if code or not c:
            return self._echec(code)
        appelle(c, 1)
        self.controle = c
        v = self.vue = lis(c, 25)
        s = lis(v, 3)
        appelle(s, 10, (w.BOOL,), False)  # pas de barre d'etat
        appelle(s, 12, (w.BOOL,), False)  # pas d'outils de developpement
        for n, f in ((7, self._navigue), (15, self._arrive), (25, self._meurt), (44, self._nouvelle), (46, self._titre)):
            jeton = ctypes.c_int64()
            appelle(v, n, (H, H), rappel(f), ctypes.byref(jeton))
        self._taille()
        self.va(self.page)
        appelle(c, 12, (I,), 0)

    def va(self, page):
        if not self.vue:
            self.page = page or self.page
            return
        i = client.infos()
        if not i:
            return
        self.local = f"http://127.0.0.1:{i['port']}/"
        a = f"{self.local}?cle={i['cle']}"
        if self.perdue or a != self.adresse:
            self.adresse, self.perdue = a, False
            appelle(self.vue, 5, (w.LPCWSTR,), f'{a}&vue={page}')
        elif page:
            appelle(self.vue, 5, (w.LPCWSTR,), f'{self.local}#{page}')

    # --- evenements de la page
    def _dehors(self, x):
        "Un lien exterieur s'ouvre dans le navigateur de la personne, pas ici."
        if x.startswith(('http://', 'https://')):
            os.startfile(x)

    def _navigue(self, _, e):
        x = texte(e, 3)
        if not x.startswith(self.local):
            appelle(e, 8, (w.BOOL,), True)
            self._dehors(x)

    def _nouvelle(self, _, e):
        appelle(e, 6, (w.BOOL,), True)
        self._dehors(texte(e, 3))

    def _arrive(self, _, e):
        ok = w.BOOL()
        appelle(e, 3, (H,), ctypes.byref(ok))
        self.perdue = not ok.value

    def _meurt(self, *_):
        self.perdue = True  # rouvrir Claudia repart de l'adresse complete

    def _titre(self, *_):
        u.SetWindowTextW(self.h, texte(self.vue, 48) or 'Claudia')

    # --- evenements de la fenetre
    def _taille(self):
        r = w.RECT()
        u.GetClientRect(self.h, ctypes.byref(r))
        appelle(self.controle, 6, (w.RECT,), r)

    def _message(self, h, m, a, b):
        try:
            if m == WM_SIZE and self.controle:
                appelle(self.controle, 4, (w.BOOL,), a != 1)  # reduite : la page se repose
                if a != 1:
                    self._taille()
            elif m == WM_MOVE and self.controle:
                appelle(self.controle, 23)
            elif m == WM_SETFOCUS and self.controle:
                appelle(self.controle, 12, (I,), 0)
            elif m == WM_DPICHANGED:
                r = w.RECT.from_address(b)
                u.SetWindowPos(h, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x14)
                return 0
            elif m == WM_COPYDATA:
                c = COPIE.from_address(b)
                if c.n == 1 and c.taille < 200:
                    x = ctypes.string_at(c.p, c.taille).decode('utf8', 'replace') if c.taille else ''
                    if all(y.isalnum() or y == '/' for y in x):
                        self.va(x)
                return 1
            elif m == WM_CLOSE and self.controle:
                appelle(self.controle, 24)
                self.controle = self.vue = None
            elif m == WM_DESTROY:
                u.PostQuitMessage(0)
                return 0
        except Exception as e:
            journal(f'erreur fenetre : {e!r}')
        return u.DefWindowProcW(h, m, a, b)

    def tourne(self):
        m = w.MSG()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            u.TranslateMessage(ctypes.byref(m))
            u.DispatchMessageW(ctypes.byref(m))
        return not self.rate


def main(page=''):
    k.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() == 183:  # une autre s'ouvre ou est ouverte
        import time
        for _ in range(50):
            if devant(page):
                return
            time.sleep(.1)
        return
    ctypes.WinDLL('shell32').SetCurrentProcessExplicitAppUserModelID('LyannEpitech.Claudia')
    u.SetProcessDpiAwarenessContext(H(-4))
    try:
        o.CoInitializeEx(None, 2)
        ok = Fenetre(page).tourne()
    except OSError as e:
        journal(f'erreur fenetre : {e!r}')
        ok = False
    if not ok:
        from claudia.__main__ import dans_navigateur
        dans_navigateur(page)


if __name__ == '__main__':
    main(*sys.argv[1:2])

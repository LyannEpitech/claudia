"""Ce qui change entre Windows et Linux, hors son et dessin : processus, presse-papiers, bips, ouvertures, capture, dossiers. Bibliotheque standard seulement."""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

WINDOWS = sys.platform == 'win32'
SANS_FENETRE = 0x08000000 if WINDOWS else 0  # Linux refuse toute autre valeur que 0


def python():
    "Le Python de ce projet, avec ses entrees et sorties (jamais pythonw)."
    return os.path.join(os.path.dirname(sys.executable), 'python.exe') if WINDOWS else sys.executable


def lance_detache(arguments, **k):
    "Lance un service, sans fenetre, qui survit a celui qui l'a lance."
    if WINDOWS:
        return subprocess.Popen([str(Path(sys.executable).with_name('pythonw.exe')), *arguments], creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, **k)
    return subprocess.Popen([sys.executable, *arguments], start_new_session=True, **k)


def lance_orphelin(arguments, dossier, sortie):
    """Lance un programme qui n'est l'enfant de personne : tue() sur nous ne l'atteint pas. Un intermediaire le lance, puis se termine."""
    code = ("import json, subprocess, sys; from claudia import systeme\n"
            "with open(sys.argv[2], 'a') as f: systeme.lance_detache(json.loads(sys.argv[1]), stdin=subprocess.DEVNULL, stdout=f, stderr=f)")
    try:
        return not subprocess.run([python(), '-c', code, json.dumps(arguments), str(sortie)], cwd=dossier, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SANS_FENETRE, timeout=30).returncode
    except (OSError, subprocess.TimeoutExpired):
        return False


# --- processus
def _commande(pid):
    "Linux : arguments d'un processus ; vide s'il n'existe plus (ou s'il est mort sans avoir ete releve)."
    try:
        return Path(f'/proc/{int(pid)}/cmdline').read_bytes().decode('utf8', 'replace').split('\0')
    except OSError:
        return ['']


def vivant(pid, module):
    "Vrai si ce numero de processus est toujours le notre (le systeme reutilise les numeros)."
    if not WINDOWS:
        return module in _commande(pid)
    r = subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}").CommandLine'],
                       capture_output=True, text=True, errors='replace', creationflags=SANS_FENETRE)
    return module in (r.stdout or '')


def semble_vivant(pid):
    "Comme vivant, en une fraction de milliseconde, sans verifier le module : bon pour afficher, pas pour arreter."
    if not WINDOWS:
        return os.path.basename(_commande(pid)[0]).startswith('python')
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.OpenProcess(0x1000, False, int(pid)))
    if not h:
        return False
    code, nom_, n = ctypes.c_ulong(), ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ok = k.GetExitCodeProcess(h, ctypes.byref(code)) and code.value == 259 and k.QueryFullProcessImageNameW(h, 0, nom_, ctypes.byref(n))
    k.CloseHandle(h)
    return bool(ok) and os.path.basename(nom_.value).lower().startswith('python')


def _descendants(pid):
    fils = {}
    for p in Path('/proc').iterdir():
        if p.name.isdigit():
            try:
                fils.setdefault(int((p / 'stat').read_text().rsplit(')', 1)[1].split()[1]), []).append(int(p.name))
            except (OSError, IndexError, ValueError):
                pass
    L = [int(pid)]
    for p in L:
        L += fils.get(p, [])
    return L


def tue(pid):
    "Arrete un processus lance par nous, et ses enfants."
    if WINDOWS:
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, creationflags=SANS_FENETRE)
        return
    L = _descendants(pid)
    for s in (signal.SIGTERM, signal.SIGKILL):
        for p in L:
            try:
                os.kill(p, s)
            except OSError:
                pass
        fin = time.time() + 1
        while any(_commande(p) != [''] for p in L) and time.time() < fin:
            time.sleep(.02)
        L = [p for p in L if _commande(p) != ['']]


# --- terminal
def terminal(commande, env, fin):
    "Ouvre un terminal visible sur cette commande. Il se ferme si elle reussit ; sinon il reste, avec le texte fin. Renvoie False si aucun terminal ne s'ouvre ici."
    if WINDOWS:
        subprocess.Popen('cmd /d /s /c "' + subprocess.list2cmdline(commande) + ' || pause"', creationflags=0x10, env=env)  # une nouvelle console
        return True
    c = ['sh', '-c', '"$@" || { printf "\\n%s" "$0"; read -r _; }', fin, *commande]
    for t, *option in (('ptyxis', '--standalone', '--'), ('gnome-terminal', '--'), ('kgx', '--'), ('konsole', '-e'), ('xfce4-terminal', '-x'), ('tilix', '-e'), ('mate-terminal', '-x'), ('kitty',), ('alacritty', '-e'), ('foot',), ('wezterm', 'start', '--'), ('x-terminal-emulator', '-e'), ('xterm', '-e')):
        if shutil.which(t):
            p = subprocess.Popen([t, *option, *c], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                if p.wait(1.5):  # pas d'ecran, option refusee : au suivant
                    continue
            except subprocess.TimeoutExpired:
                threading.Thread(target=p.wait, daemon=True).start()
            return True
    return False


# --- presse-papiers
def copie(x):
    "Met un texte dans le presse-papiers."
    if WINDOWS:
        subprocess.run(['powershell', '-NoProfile', '-Command', 'Set-Clipboard -Value $env:CLAUDIA_COPIE'], env={**os.environ, 'CLAUDIA_COPIE': x}, creationflags=SANS_FENETRE, timeout=15, check=True)
        return
    for c in (['wl-copy'], ['xclip', '-selection', 'clipboard'], ['xsel', '--clipboard', '--input']):
        if shutil.which(c[0]):
            subprocess.run(c, input=x.encode('utf8'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=True)
            return
    raise OSError('presse-papiers : installe wl-clipboard ou xclip')


# --- son
def temporaire():
    "Dossier des sons calcules. Windows : chemin court, car MCI refuse les chemins trop longs."
    return os.environ.get('TEMP', '.') if WINDOWS else os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir()


def lecteur(fichier):
    "Linux : commande qui joue un fichier wav (PipeWire, PulseAudio ou ALSA)."
    for c in (['pw-play', '--latency', '20ms'], ['paplay'], ['aplay', '-q']):
        if shutil.which(c[0]):
            return [*c, fichier]
    raise OSError('aucun lecteur de son : installe pipewire-bin ou alsa-utils')


def _fichier_bip(frequence, duree):
    from array import array
    from math import pi, sin
    f, n = os.path.join(temporaire(), f'claudia-bip-{frequence}-{duree}.wav'), 44100 * duree // 1000
    if os.path.exists(f):
        return f
    tmp = f'{f}.{os.getpid()}'
    with wave.open(tmp, 'wb') as w:
        w.setparams((1, 2, 44100, 0, 'NONE', ''))
        w.writeframes(array('h', (int(6000 * min(1, i / 200, (n - i) / 200) * sin(2 * pi * frequence * i / 44100)) for i in range(n))).tobytes())
    os.replace(tmp, f)
    return f


def bip(frequence, duree, attend=True):
    "Bip, en hertz et en millisecondes. Un son en panne n'arrete jamais Claudia."
    try:
        if WINDOWS:
            import winsound
            winsound.Beep(frequence, duree)
            return
        p = subprocess.Popen(lecteur(_fichier_bip(frequence, duree)), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if attend:
            p.wait(3)
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        pass


# --- dossiers
def dossier_donnees():
    "Donnees de Claudia (reglages, base, modeles), hors du depot."
    if WINDOWS:
        return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Claudia'
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'claudia'


def langue():
    "Langue du systeme : fr ou en."
    if WINDOWS:
        import ctypes
        return 'fr' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x0c else 'en'
    x = next((v for v in map(os.environ.get, ('LC_ALL', 'LC_MESSAGES', 'LANG')) if v), '')
    return 'fr' if x.lower().startswith('fr') else 'en'


# --- presse-papiers en lecture, ouvertures, notifications, capture
def colle():
    "Texte du presse-papiers."
    if WINDOWS:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', '[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw'], capture_output=True, creationflags=SANS_FENETRE, timeout=15)
        return r.stdout.decode('utf8', 'replace').strip()
    for c in (['wl-paste', '-n'], ['xclip', '-selection', 'clipboard', '-o'], ['xsel', '--clipboard', '--output']):
        if shutil.which(c[0]):
            return subprocess.run(c, capture_output=True, timeout=5).stdout.decode('utf8', 'replace').strip()
    raise OSError('presse-papiers : installe wl-clipboard ou xclip')


def ouvre(cible):
    "Ouvre une adresse, un dossier ou un fichier avec le programme habituel."
    if WINDOWS:
        os.startfile(cible)
        return
    subprocess.Popen(['xdg-open', str(cible)], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def applications():
    "{nom affiche: lanceur} des applications installees."
    L = {}
    if WINDOWS:
        for b in (os.environ.get('ProgramData', ''), os.environ.get('APPDATA', '')):
            for p in Path(b, 'Microsoft', 'Windows', 'Start Menu', 'Programs').rglob('*.lnk'):
                L.setdefault(p.stem, str(p))
        return L
    dossiers = [Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share'), *map(Path, (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':')), Path('/var/lib/snapd/desktop')]
    for d in dossiers:
        for p in (d / 'applications').glob('*.desktop'):
            x = p.read_text(encoding='utf8', errors='replace').split('\n[', 1)[0]
            v = dict(l.split('=', 1) for l in x.splitlines() if '=' in l)
            if v.get('Type') == 'Application' and v.get('NoDisplay') != 'true' and v.get('Name'):
                L.setdefault(v['Name'], p.stem)
                L.setdefault(v.get('Name[fr]') or v['Name'], p.stem)
    return L


def lance_application(lanceur):
    if WINDOWS:
        os.startfile(lanceur)
    else:
        subprocess.Popen(['gtk-launch', lanceur], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notifie(titre, texte):
    if not WINDOWS and shutil.which('notify-send'):
        subprocess.Popen(['notify-send', '-a', 'Claudia', titre, texte[:300]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


CAPTURE_WIN = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; $i=New-Object Drawing.Bitmap $b.Width,$b.Height; "
               "$g=[Drawing.Graphics]::FromImage($i); $g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size); $i.Save($env:CLAUDIA_F,[Drawing.Imaging.ImageFormat]::Png)")


def capture(sortie):
    "Image PNG de l'ecran. Leve OSError si aucun outil n'est present."
    if WINDOWS:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', CAPTURE_WIN], env={**os.environ, 'CLAUDIA_F': str(sortie)}, creationflags=SANS_FENETRE, capture_output=True, timeout=20)
    else:
        c = next((c for c in (['gnome-screenshot', '-f'], ['spectacle', '-b', '-n', '-o'], ['grim'], ['scrot', '-o']) if shutil.which(c[0])), None)
        if not c:
            raise OSError("aucun outil de capture : installe gnome-screenshot, spectacle, grim ou scrot, ou glisse une image dans le dashboard")
        r = subprocess.run([*c, str(sortie)], capture_output=True, timeout=20)
    if r.returncode or not os.path.exists(sortie):
        raise OSError('capture impossible')

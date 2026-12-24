"""Construit l'app : un Python autonome, les bibliotheques et Claudia, puis l'installateur du systeme courant.

    python paquet/construire.py 0.1.3        → dist/

Le code reste en clair, sans compilation : ce qui est publie est ce qu'on lit ici."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
WINDOWS = os.name == 'nt'
PYTHON, DATE = '3.12.16', '20261215'
SOURCE = 'https://github.com/astral-sh/python-build-standalone/releases/download/{d}/cpython-{v}%2B{d}-{s}-install_only_stripped.tar.gz'
SYSTEME, EMPREINTE = {
    True: ('x86_64-pc-windows-msvc', '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da'),
    False: ('x86_64-unknown-linux-gnu', '482ab7e324d42b0701f9ae88a8a86e9591b84a9a89d69e91d760796474609aad')}[WINDOWS]
# Le composant de Microsoft qui ouvre WebView2 dans notre fenetre (licence BSD, copiee a cote)
WEBVIEW2 = 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4443.33/microsoft.web.webview2.1.0.4443.33.nupkg'
EMPREINTE_WEBVIEW2 = 'a570cb0767db31c525040c4f889aa32cedbd71ff92d5fc2e0e98b85f9530d44b'


def lance(*c, **k):
    print('+', *c, flush=True)
    subprocess.run([str(x) for x in c], check=True, **k)


def telecharge(url, f, empreinte):
    urllib.request.urlretrieve(url, f)
    if hashlib.sha256(f.read_bytes()).hexdigest() != empreinte:
        raise SystemExit(f"L'empreinte de {f.name} n'est pas celle attendue.")
    return f


def python_autonome(ou):
    f = telecharge(SOURCE.format(d=DATE, v=PYTHON, s=SYSTEME), ou.parent / 'python.tar.gz', EMPREINTE)
    with tarfile.open(f) as t:
        t.extractall(ou, filter='data')  # cree ou/python
    f.unlink()
    return ou / 'python' / ('python.exe' if WINDOWS else 'bin/python3')


def webview2(ou):
    f = telecharge(WEBVIEW2, ou / 'webview2.zip', EMPREINTE_WEBVIEW2)
    with zipfile.ZipFile(f) as z:
        (ou / 'WebView2Loader.dll').write_bytes(z.read('build/native/x64/WebView2Loader.dll'))
        (ou / 'WebView2Loader-LICENSE.txt').write_bytes(z.read('LICENSE.txt'))
    f.unlink()


def assemble(ou, version):
    "ou/python, ou/app et le lanceur"
    py = python_autonome(ou)
    lance(py, '-m', 'pip', 'install', '--no-cache-dir', '--only-binary', ':all:', '--disable-pip-version-check', '-r', RACINE / 'requirements.txt')
    app = ou / 'app'
    shutil.copytree(RACINE / 'claudia', app / 'claudia', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for n in ('LICENSE', 'README.md', 'requirements.txt'):
        shutil.copy(RACINE / n, app)
    i = app / 'claudia' / '__init__.py'
    s, n = re.subn(r'__version__ = "[^"]+"', f'__version__ = "{version}"', i.read_text(encoding='utf8'))
    assert n == 1
    i.write_text(s, encoding='utf8')
    paquets = ou / 'python' / ('Lib' if WINDOWS else 'lib/python3.12') / 'site-packages'
    (paquets / 'claudia.pth').write_text(os.path.relpath(app, paquets) + '\n', encoding='utf8')
    # -P : un fichier du dossier courant ne remplace jamais un module de Claudia. -s : rien de la personne ne s'y melange.
    if WINDOWS:
        webview2(app / 'claudia' / 'affichage')
        shutil.copy(RACINE / 'paquet' / 'claudia.ico', app / 'claudia' / 'affichage')
        (ou / 'bin').mkdir()
        (ou / 'bin' / 'claudia.cmd').write_text('@"%~dp0..\\python\\python.exe" -Ps -m claudia %*\r\n', encoding='ascii', newline='')
    else:
        (ou / 'claudia').write_text('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/python/bin/python3" -Ps -m claudia "$@"\n')
        (ou / 'claudia').chmod(0o755)
    lance(py, '-m', 'compileall', '-q', '--invalidation-mode', 'checked-hash', app / 'claudia')


def deb(ou, dist, version):
    r = ou.parent / 'deb'
    shutil.copytree(ou, r / 'opt' / 'claudia', symlinks=True)
    for d in ('DEBIAN', 'usr/bin', 'usr/share/applications', 'usr/share/icons/hicolor/scalable/apps', 'usr/share/doc/claudia-assistante'):
        (r / d).mkdir(parents=True)
    (r / 'usr/bin/claudia').symlink_to('/opt/claudia/claudia')
    shutil.copy(RACINE / 'claudia/page/icone.svg', r / 'usr/share/icons/hicolor/scalable/apps/claudia-assistante.svg')
    shutil.copy(RACINE / 'LICENSE', r / 'usr/share/doc/claudia-assistante/copyright')
    (r / 'usr/share/applications/claudia-assistante.desktop').write_text('''[Desktop Entry]
Type=Application
Name=Claudia
Comment=Voice assistant for people who code
Comment[fr]=Assistante vocale, orientée code
Exec=/usr/bin/claudia ouvrir
Icon=claudia-assistante
Terminal=false
Categories=Development;Utility;
StartupWMClass=claudia-assistante
''', encoding='utf8')
    ko = sum(f.stat().st_size for f in r.rglob('*') if f.is_file() and not f.is_symlink()) // 1024
    (r / 'DEBIAN/control').write_text(f'''Package: claudia-assistante
Version: {version.replace('-', '~')}
Architecture: amd64
Maintainer: LyannEpitech <226083668+LyannEpitech@users.noreply.github.com>
Installed-Size: {ko}
Depends: libc6 (>= 2.31), libcairo2, libpango-1.0-0, libpangocairo-1.0-0, libx11-6, libxext6, xdg-utils
Recommends: git, pipewire-bin | alsa-utils, python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, gstreamer1.0-pipewire, libnotify-bin
Conflicts: claudia
Section: utils
Priority: optional
Homepage: https://github.com/LyannEpitech/claudia
Description: Assistante vocale, orientée code
 Tu lui parles, elle travaille dans tes projets et te répond à voix haute.
 Demande Claude Code, installé et connecté à ton compte.
''', encoding='utf8')
    # Avant une mise a jour ou un retrait : arrete les programmes de ce paquet, reconnus a leur chemin
    p = r / 'DEBIAN/prerm'
    p.write_text("#!/bin/sh\npkill -f '^/opt/claudia/python/bin/python3 ' || true\npkill -f '^/usr/bin/python3 -Es /opt/claudia/app/' || true\nexit 0\n")
    p.chmod(0o755)
    lance('dpkg-deb', '--root-owner-group', '-Zxz', '--build', r, dist / 'Claudia-Linux-x64.deb')
    shutil.rmtree(r)


def main():
    version = sys.argv[1]
    if not re.fullmatch(r'\d+\.\d+\.\d+(-unstable\.\d+)?', version):
        raise SystemExit('version attendue : 1.2.3 ou 1.2.3-unstable.4')
    travail, dist = RACINE / 'construction', RACINE / 'dist'
    for d in (travail, dist):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
    ou = travail / 'claudia'
    ou.mkdir()
    assemble(ou, version)
    if WINDOWS:
        iscc = shutil.which('iscc') or r'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
        lance(iscc, f'/DVersion={version}', f'/DSource={ou}', f'/O{dist}', RACINE / 'paquet' / 'claudia.iss')
    else:
        deb(ou, dist, version)
        lance('tar', '--owner=0', '--group=0', '-czf', dist / 'Claudia-Linux-x64.tar.gz', '-C', travail, 'claudia')
    for f in dist.iterdir():
        print(f.name, f.stat().st_size // 1_000_000, 'Mo')


if __name__ == '__main__':
    main()

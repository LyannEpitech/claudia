"""Son et touche « parler » sous Linux : outils de PipeWire (ou d'ALSA), et serveur X pour la touche. Voir claudia.voix.audio.

Aucun droit particulier : le clavier n'est pas ecoute a la source (/dev/input). Sous Wayland, la touche est donc vue
quand une fenetre X11 est devant ; ailleurs restent le mot d'appel, le bouton du dashboard et « claudia parler » (a lier a un raccourci du bureau)."""
import functools
import json
import os
import select
import shutil
import subprocess
import time

from claudia import config, systeme, x11

MAX = 59  # secondes
_son = None


def appuyee():
    return x11.touche_enfoncee(config.touche())


def _sources():
    "(identifiant, nom lisible) des micros."
    try:
        L = json.loads(subprocess.run(['pw-dump'], capture_output=True, timeout=5).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    P = [(o.get('info') or {}).get('props') or {} for o in L]
    return [(p['node.name'], p.get('node.description') or p['node.name']) for p in P if str(p.get('media.class')).startswith('Audio/Source') and p.get('node.name')]


def micros():
    return [n for _, n in _sources()]


@functools.lru_cache(None)
def _brut():
    "Les versions recentes de pw-record ajoutent un en-tete, sauf avec --raw ; les anciennes ne connaissent pas cette option."
    r = subprocess.run(['pw-record', '--help'], capture_output=True, text=True)
    return ['--raw'] if '--raw' in r.stdout + r.stderr else []


def _micro():
    "Programme qui ecrit le son du micro, en continu : entiers 16 bits, 16 kHz, mono."
    if shutil.which('pw-record'):
        cible = next((i for i, n in _sources() if config.lis('micro').lower() in n.lower()), None) if config.lis('micro') else None
        c = ['pw-record', *_brut(), '--rate', '16000', '--channels', '1', '--format', 's16', '--latency', '20ms', *(['--target', cible] if cible else []), '-']
    elif shutil.which('arecord'):
        c = ['arecord', '-q', '-t', 'raw', '-f', 'S16_LE', '-r', '16000', '-c', '1']
    else:
        raise OSError('aucun enregistreur : installe pipewire-bin ou alsa-utils')
    return subprocess.Popen(c, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)


def _ferme(p):
    p.terminate()
    try:
        p.wait(1)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
    p.stdout.close()


def _lit(p, delai):
    "Ce qui est arrive : None si rien pendant « delai », vide si le micro s'est arrete."
    return os.read(p.stdout.fileno(), 65536) if select.select([p.stdout], [], [], delai)[0] else None


def _flottants(b):
    import numpy as np
    return np.frombuffer(bytes(b[:len(b) & ~1]), np.int16).astype(np.float32) / 32768


def enregistre(go, log):
    try:
        p = _micro()
    except OSError as e:
        log(f'erreur micro {e}')
        return _flottants(b'')
    b, t, fin = bytearray(), time.time(), None
    try:
        while time.time() - t < MAX and (fin is None or time.time() < fin):
            x = _lit(p, .02)
            if x == b'':
                log(f'erreur micro, code {p.wait()}')
                break
            if x:
                if not b:
                    systeme.bip(880, 80, attend=False)  # le micro ecoute vraiment : on peut parler
                b += x
            if fin is None and not go():
                fin = time.time() + .15
    finally:
        _ferme(p)
    systeme.bip(1200, 50)
    return _flottants(b)


def ecoute(n, actif, log):
    try:
        p = _micro()
    except OSError as e:
        log(f'erreur micro veille {e}')
        time.sleep(10)
        return
    b, vu, recu = bytearray(), time.time(), False
    log('veille active')
    try:
        while actif() and time.time() - vu < 5:
            x = _lit(p, .1)
            if x == b'':
                break
            if x:
                b += x
                vu, recu = time.time(), True
            while len(b) >= 2 * n:
                t, b = b[:2 * n], b[2 * n:]
                yield _flottants(t)
    finally:
        _ferme(p)
        log('veille arretee')
    time.sleep(.5 if recu else 10)


def joue(fichier, continuer):
    global _son
    p = _son = subprocess.Popen(systeme.lecteur(fichier), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while p.poll() is None:
        if not continuer():
            p.kill()
        time.sleep(.02)
    if p.returncode > 0:
        raise OSError(f'lecture du son : code {p.returncode}')


def coupe():
    p = _son
    if p and p.poll() is None:
        p.kill()

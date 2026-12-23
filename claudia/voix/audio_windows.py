"""Son et touche « parler » sous Windows, par winmm. Voir claudia.voix.audio."""
import ctypes
import time
import winsound
from ctypes import wintypes as w

from claudia import config

mm, u = ctypes.windll.winmm, ctypes.windll.user32
H = ctypes.c_void_p


class FMT(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('tag', w.WORD), ('ch', w.WORD), ('rate', w.DWORD), ('bps', w.DWORD), ('align', w.WORD), ('bits', w.WORD), ('cb', w.WORD)]


class HDR(ctypes.Structure):
    _fields_ = [('data', H), ('len', w.DWORD), ('rec', w.DWORD), ('user', H), ('flags', w.DWORD), ('loops', w.DWORD), ('next', H), ('res', H)]


class CAPS(ctypes.Structure):
    _fields_ = [('mid', w.WORD), ('pid', w.WORD), ('ver', w.DWORD), ('name', w.WCHAR * 32), ('formats', w.DWORD), ('ch', w.WORD), ('r', w.WORD)]


mm.waveInOpen.argtypes = [ctypes.POINTER(H), w.UINT, ctypes.POINTER(FMT), H, H, w.DWORD]
mm.waveInGetDevCapsW.argtypes = [ctypes.c_size_t, ctypes.POINTER(CAPS), w.UINT]
for n in ('waveInPrepareHeader', 'waveInAddBuffer', 'waveInUnprepareHeader'):
    getattr(mm, n).argtypes = [H, ctypes.POINTER(HDR), w.UINT]
for n in ('waveInStart', 'waveInReset', 'waveInClose'):
    getattr(mm, n).argtypes = [H]


def appuyee():
    return bool(u.GetAsyncKeyState(config.touche()) & 0x8000)


def micros():
    L = []
    for i in range(mm.waveInGetNumDevs()):
        c = CAPS()
        if not mm.waveInGetDevCapsW(i, ctypes.byref(c), ctypes.sizeof(c)):
            L.append(c.name)
    return L


def _micro():
    for i in range(mm.waveInGetNumDevs()):
        c = CAPS()
        mm.waveInGetDevCapsW(i, ctypes.byref(c), ctypes.sizeof(c))
        if config.lis('micro') and config.lis('micro').lower() in c.name.lower():
            return i
    return 0xFFFFFFFF


def _ouvre():
    h = H()
    return h, mm.waveInOpen(ctypes.byref(h), _micro(), ctypes.byref(FMT(1, 1, 16000, 32000, 2, 16, 0)), None, None, 0)


def _flottants(b, d):
    import numpy as np
    return np.frombuffer(b.raw[:d.rec], np.int16).astype(np.float32) / 32768


def enregistre(go, log):
    import numpy as np
    h, r = _ouvre()
    if r:
        log(f'erreur micro {r}')
        return np.zeros(0, np.float32)
    b = ctypes.create_string_buffer(32000 * 60)
    d = HDR(data=ctypes.addressof(b), len=len(b))
    z = ctypes.sizeof(d)
    mm.waveInPrepareHeader(h, ctypes.byref(d), z)
    mm.waveInAddBuffer(h, ctypes.byref(d), z)
    mm.waveInStart(h)
    winsound.Beep(880, 80)
    t = time.time()
    while go() and time.time() - t < 59:
        time.sleep(.02)
    time.sleep(.15)
    mm.waveInReset(h)
    winsound.Beep(1200, 50)
    a = _flottants(b, d)
    mm.waveInUnprepareHeader(h, ctypes.byref(d), z)
    mm.waveInClose(h)
    return a


def ecoute(n, actif, log):
    z = ctypes.sizeof(HDR)
    h, r = _ouvre()
    if r:
        log(f'erreur micro veille {r}')
        time.sleep(10)
        return
    B = []
    for _ in range(12):
        b = ctypes.create_string_buffer(n * 2)
        d = HDR(data=ctypes.addressof(b), len=len(b))
        B.append((b, d))
        mm.waveInPrepareHeader(h, ctypes.byref(d), z)
        mm.waveInAddBuffer(h, ctypes.byref(d), z)
    mm.waveInStart(h)
    i, vu = 0, time.time()
    log('veille active')
    try:
        while actif() and time.time() - vu < 5:
            b, d = B[i]
            if not d.flags & 1:
                time.sleep(.02)
                continue
            x = _flottants(b, d)
            d.flags &= ~1
            mm.waveInAddBuffer(h, ctypes.byref(d), z)
            i, vu = (i + 1) % 12, time.time()
            yield x
    finally:
        mm.waveInReset(h)
        for b, d in B:
            mm.waveInUnprepareHeader(h, ctypes.byref(d), z)
        mm.waveInClose(h)
        log('veille arretee')
    time.sleep(.5)


def _mci(c):
    "Lecture par MCI (winmm) : on sait vraiment quand le son se termine."
    b = ctypes.create_unicode_buffer(128)
    mm.mciSendStringW(c, b, 128, None)
    return b.value


def joue(fichier, continuer):
    _mci('close claudia')
    _mci(f'open "{fichier}" type waveaudio alias claudia')
    _mci('play claudia')
    while continuer() and _mci('status claudia mode') == 'playing':
        time.sleep(.03)
    _mci('close claudia')


def coupe():
    _mci('stop claudia')

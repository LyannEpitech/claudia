"""Voix de secours sous Linux, dans un programme a part (voir secours.parle) : libespeak-ng, presente sur la plupart des bureaux, sinon speech-dispatcher.

Lit CLAUDIA_T (texte), CLAUDIA_L (langue) et CLAUDIA_F (fichier wav a ecrire ; vide : dit le texte)."""
import ctypes
import os
import subprocess
import tempfile
import wave


def calcule(texte, langue, fichier):
    e, morceaux = ctypes.CDLL('libespeak-ng.so.1'), []
    taux = e.espeak_Initialize(2, 0, None, 0)  # 2 : calcul immediat, sans jouer
    if taux <= 0:
        raise OSError('espeak indisponible')

    @ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
    def recoit(son, n, _):
        if son and n > 0:
            morceaux.append(ctypes.string_at(son, 2 * n))
        return 0

    e.espeak_SetSynthCallback(recoit)
    if e.espeak_SetVoiceByName(f'{langue}+f3'.encode()):  # f3 : voix de femme
        e.espeak_SetVoiceByName(langue.encode())
    b = texte.encode('utf8') + b'\0'
    e.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    if e.espeak_Synth(b, len(b), 0, 1, 0, 1, None, None) or not morceaux:
        raise OSError('espeak en panne')
    with wave.open(fichier, 'wb') as w:
        w.setparams((1, 2, taux, 0, 'NONE', ''))
        w.writeframes(b''.join(morceaux))


def main():
    from claudia import systeme
    texte, langue, sortie = os.environ['CLAUDIA_T'], os.environ.get('CLAUDIA_L') or 'fr', os.environ.get('CLAUDIA_F')
    if sortie:
        return calcule(texte, langue, sortie)
    with tempfile.NamedTemporaryFile(prefix='claudia-secours-', suffix='.wav', dir=systeme.temporaire()) as f:
        try:
            calcule(texte, langue, f.name)
            c = systeme.lecteur(f.name)
        except OSError:
            c = ['spd-say', '--wait', '-l', langue, '--', texte]
        subprocess.run(c, check=True)


if __name__ == '__main__':
    main()

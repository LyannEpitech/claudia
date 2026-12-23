"""Micro, haut-parleurs et touche « parler », selon le systeme. Memes fonctions des deux cotes :

appuyee()                  la touche « parler » est-elle enfoncee ?
enregistre(go, log)        le son du micro tant que go() est vrai, 59 s au plus : float32, 16 kHz, mono
ecoute(n, actif, log)      genere des trames de n echantillons tant que actif() est vrai
joue(fichier, continuer)   joue un wav jusqu'au bout, ou jusqu'a ce que continuer() soit faux
coupe()                    arrete le son en cours
micros()                   noms des micros"""
from claudia import systeme

if systeme.WINDOWS:
    from claudia.voix.audio_windows import appuyee, coupe, ecoute, enregistre, joue, micros  # noqa: F401
else:
    from claudia.voix.audio_linux import appuyee, coupe, ecoute, enregistre, joue, micros  # noqa: F401

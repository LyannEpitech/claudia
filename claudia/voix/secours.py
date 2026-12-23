"""Voix de secours : celle de Windows, ou eSpeak sous Linux, sans rien a installer. Sert a dire les pannes, et a parler si Piper ne marche pas."""
import os
import subprocess
import sys
import time

from claudia import config, systeme

SCRIPT = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "$v=$s.GetInstalledVoices()|Where-Object{$_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $env:CLAUDIA_L}|Sort-Object {$_.VoiceInfo.Gender -ne 'Female'}|Select-Object -First 1; "  # Claudia est une femme : sa voix aussi, s'il y en a une
          "if($v){$s.SelectVoice($v.VoiceInfo.Name)}; if($env:CLAUDIA_F){$s.SetOutputToWaveFile($env:CLAUDIA_F)}; $s.Rate=1; $s.Speak($env:CLAUDIA_T); $s.Dispose()")
_vues = {}


def parle(texte, fichier=''):
    "Dit le texte (ou l'ecrit dans un fichier wav). Renvoie le processus."
    c = ['powershell', '-NoProfile', '-Command', SCRIPT] if systeme.WINDOWS else [sys.executable, '-m', 'claudia.voix.espeak']
    return subprocess.Popen(c, cwd=config.RACINE, env={**os.environ, 'CLAUDIA_T': texte, 'CLAUDIA_L': config.langue(), 'CLAUDIA_F': fichier},
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=systeme.SANS_FENETRE)


def panne(cle, texte, log=lambda m: None, delai=120):
    "Signale une panne : bip grave et voix de secours. La meme panne n'est redite qu'apres « delai » secondes. Renvoie Vrai si elle a ete dite."
    log(f'panne {cle} : {texte}')
    if time.time() - _vues.get(cle, 0) < delai:
        return False
    _vues[cle] = time.time()
    systeme.bip(300, 150)
    systeme.bip(220, 250)
    parle(texte)
    return True

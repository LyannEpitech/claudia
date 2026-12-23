"""Service vocal : micro, mot d'appel, transcription, voix. Tout le son reste sur ce PC, et rien n'en est enregistre.

Il recoit ses ordres du coeur (« dis », « tais-toi », « ecoute ») et lui rend du texte. Une panne se dit, avec la voix de secours s'il le faut."""
import json
import os
import queue
import re
import sys
import threading
import time
import wave

import numpy as np

from claudia import client, config, systeme
from claudia.config import tr
from claudia.voix import audio, eveil, secours

ESSAI = 7   # trames muettes (50 ms) avant une premiere transcription, sans attendre la fin de phrase
log = config.journal('voix')


class Parleur:
    "Calcule et joue les phrases. La suivante se prepare pendant que la precedente est dite."

    def __init__(self, change=lambda e: None):
        self.Q, self.prets, self.gen, self.reste, self.change = queue.Queue(), queue.Queue(2), 0, 0, change
        self.verrou, self.pret, self.fin_parole, self.dossier = threading.Lock(), threading.Event(), 0, systeme.temporaire()

    def demarre(self):
        for f in (self._calcule, self._joue):
            threading.Thread(target=f, daemon=True).start()

    def dis(self, x):
        with self.verrou:
            self.reste += 1
        self.Q.put((self.gen, x))

    def coupe(self):
        self.gen += 1
        audio.coupe()

    def _fini(self):
        with self.verrou:
            self.reste -= 1
            vide = self.reste == 0
        if vide:
            self.fin_parole = time.time()
            self.change(None)

    def _piper(self):
        from piper_tts import PiperVoice, SynthesisConfig
        v = PiperVoice.load(str(config.fichier_voix()))

        def calcule(x, f):
            pcm = b''.join(c.audio_int16_bytes for c in v.synthesize(x, SynthesisConfig(length_scale=1 / config.lis('vitesse'))))
            with wave.open(f, 'wb') as w:
                w.setparams((1, 2, v.config.sample_rate, 0, 'NONE', ''))
                w.writeframes(pcm)
        return calcule

    @staticmethod
    def _secours(x, f):
        if secours.parle(x, f).wait(20) or not os.path.getsize(f):
            raise OSError('voix de secours en panne')

    def _calcule(self):
        k = 0
        try:
            voix = self._piper()
            voix(tr('Prête.', 'Ready.'), os.path.join(self.dossier, 'claudia-voix-0.wav'))  # premier calcul plus lent : fait d'avance
        except Exception as e:
            log(f'erreur piper {e!r}')
            voix = self._secours
        self.pret.set()
        while True:
            g, x = self.Q.get()
            if g != self.gen:
                self._fini()
                continue
            k = (k + 1) % 4
            f, t = os.path.join(self.dossier, f'claudia-voix-{k}.wav'), time.time()
            try:
                try:
                    voix(x, f)
                except Exception as e:
                    if voix == self._secours:
                        raise
                    log(f'erreur piper {e!r}')
                    self._secours(x, f)
                log(f'phrase de {len(x)} signes calculee en {time.time() - t:.2f} s')
                self.prets.put((g, f))
            except Exception as e:
                log(f'erreur voix {e!r}')
                systeme.bip(300, 150)
                self._fini()

    def _joue(self):
        while True:
            g, f = self.prets.get()
            if g == self.gen:
                self.change('parle')
                try:
                    audio.joue(f, lambda: g == self.gen)
                    time.sleep(.1)
                except Exception as e:
                    log(f'erreur son {e!r}')
                    systeme.bip(300, 150)
            self._fini()


class Service:
    def __init__(self, transcrire=None):
        self.p, self.t, self.VT = Parleur(self._parole), transcrire, threading.Lock()
        self.tenu, self.attend_oui, self.dernier = threading.Event(), 0, None

    # --- vers le coeur
    def _dit(self, etat, detail=''):
        if (etat, detail) != self.dernier:
            self.dernier = etat, detail
            client.demande('/api/voix', {'etat': etat, 'detail': detail}, 5)

    def _repos(self):
        self._dit('ecoute' if config.lis('eveil') else 'coupe')

    def _parole(self, e):
        if e:
            self._dit(e)
        else:
            if self.attend_oui:
                self.attend_oui = time.time() + 12  # la question est finie : « oui » ou « non » suffit, sans le mot d'appel
            self._repos()

    def _envoie(self, texte):
        r = client.demande('/api/entendu', {'texte': texte}, 10)
        if r is None:
            secours.panne('coeur', tr('Je ne suis plus reliée à mon cœur. Relance-moi.', 'I lost my core. Please restart me.'), log)

    def transcrit(self, a):
        t = time.time()
        with self.VT:
            r = self.t(a)
        log(f'{a.size / 16000:.1f} s de son, transcrites en {time.time() - t:.2f} s')  # jamais le texte
        return r

    # --- ordres du coeur
    def ordres(self):
        while True:
            for genre, d in client.ecoute('voix'):
                if genre == 'dire':
                    if d.get('coupe'):
                        self.p.coupe()
                    if d.get('permission'):
                        self.attend_oui = time.time() + 60
                    self.p.dis(d['texte'])
                elif genre == 'taire':
                    self.p.coupe()
                elif genre == 'permission_fin':
                    self.attend_oui = 0
                elif genre == 'reglages':
                    self._repos()
                elif genre == 'parler':
                    self.tenu.clear() if (self.tenu.is_set() if d.get('bascule') else not d['actif']) else self.tenu.set()
            log('coeur perdu')
            self.p.coupe()
            self.tenu.clear()
            time.sleep(1)
            self.dernier = None
            if client.demande('/api/etat', delai=3) is None:
                self.absences = getattr(self, 'absences', 0) + 1
                if self.absences > 30:
                    os._exit(0)  # le coeur est arrete pour de bon
            else:
                self.absences = 0

    # --- mot d'appel
    def traite(self, FQ):
        E, fait, vu = eveil.Eveil(self.t_verrou), -1, (-1, '')
        while True:
            genre, no, a, neuf = FQ.get()
            if no == fait or not config.lis('eveil'):
                continue
            try:
                attend = time.time() < self.attend_oui and not self.p.reste
                if genre == 'essai':  # courte pause : deja transcrit, sans attendre la fin de phrase
                    if FQ.empty():
                        x = self.transcrit(a)
                        vu = (no, x)
                        q = eveil.reveil(x)
                        self.appel = no if q is not None or attend or time.time() < E.attend else -1
                        if (q is not None or attend) and court(q or x):
                            fait, E.attend, self.attend_oui = no, 0, 0
                            systeme.bip(1600, 60, attend=False)
                            self._envoie(q or x)
                    continue
                texte = vu[1] if vu[0] == no and not neuf else None
                if attend:
                    x = texte if texte is not None else self.transcrit(a)
                    if court(x) or eveil.reveil(x) is not None:
                        self.attend_oui = 0
                        self._envoie(eveil.reveil(x) or x)
                    continue
                r = E.phrase(a, texte=texte)
                if not r:
                    continue  # la phrase n'est pas pour elle : oubliee, sans trace
                self.p.coupe()
                if r[0] == 'appel':
                    systeme.bip(1200, 90, attend=False)
                    self._dit('enregistre')
                    threading.Timer(9, self._repos).start()
                    continue
                systeme.bip(1600, 60, attend=False)
                self._repos()
                self._envoie(r[1])
            except Exception as x:
                log(f'erreur eveil {x!r}')

    def t_verrou(self, a):
        return self.transcrit(a)

    appel, numero = -1, 0

    def decide(self, D, f, tente):
        """Que faire apres cette trame : transcrire a la premiere pause (essai), ou finir la phrase. tente : (phrase, trames de voix) du dernier essai.
        Une phrase qui ne s'adresse pas a Claudia n'est essayee qu'une fois ; si rien n'a ete dit depuis, sa transcription est reprise."""
        n = self.numero
        if f is not None:
            self.numero += 1
            return ('fin', n, f, tente != (n, D.dites)), tente
        if D.p and D.muet == ESSAI and D.voix >= 4 and len(D.p) <= 300 and (tente[0] != n or self.appel == n):
            return ('essai', n, np.concatenate(D.p), True), (n, D.voix)
        return None, tente

    def veille(self):
        "Micro ouvert seulement si le reglage est actif."
        FQ = queue.Queue(3)
        threading.Thread(target=self.traite, args=(FQ,), daemon=True).start()
        while True:
            if not config.lis('eveil'):
                time.sleep(.4)
                continue
            D, tente = eveil.Decoupe(), (-1, 0)
            for x in audio.ecoute(eveil.N, lambda: config.lis('eveil') and not self.tenu.is_set(), log):
                if x.size < eveil.N:
                    D.raz()
                    continue
                envoi, tente = self.decide(D, D.ajoute(x), tente)
                if envoi:
                    try:
                        FQ.put_nowait(envoi)
                    except queue.Full:
                        pass
            while self.tenu.is_set():
                time.sleep(.05)

    # --- touche et bouton « parler »
    def clavier(self):
        "La touche « parler », maintenue."
        while True:
            if audio.appuyee():
                self.tenu.set()
                while audio.appuyee():
                    time.sleep(.02)
                self.tenu.clear()
            time.sleep(.02)

    def parle_moi(self):
        while True:
            self.tenu.wait()
            self.p.coupe()
            self._dit('enregistre')
            a = audio.enregistre(self.tenu.is_set, log)
            self.tenu.clear()
            self._dit('transcrit')
            r = ''
            if a.size > 6400 and float(np.abs(a).max()) > .004:
                try:
                    r = self.transcrit(a)
                except Exception as e:
                    log(f'erreur transcription {e!r}')
            self._repos()
            if r:
                self.attend_oui = 0
                self._envoie(eveil.reveil(r) or r)
            else:
                systeme.bip(220, 200)

    def demarre(self):
        self._dit('demarre')
        self.p.demarre()
        if self.t is None:
            try:
                from claudia.voix.stt import Transcription
                noms = (client.demande('/api/vocabulaire', delai=20) or {}).get('L', [])
                self.t = Transcription(noms)
                self.t(np.zeros(16000, np.float32) + 1e-5)  # premier calcul plus lent : fait d'avance
            except Exception as e:
                log(f'erreur ecoute {e!r}')
                secours.panne('ecoute', tr("Je ne peux pas t'entendre : la reconnaissance vocale n'est pas installée.", "I can't hear you: speech recognition is not installed."), log)
        self.p.pret.wait(60)
        self._repos()
        F = [self.ordres] + ([self.veille, self.parle_moi, self.clavier] if self.t else [])
        for f in F:
            threading.Thread(target=f, daemon=True).start()
        print('pret' if self.t else 'pret sans micro', flush=True)


def court(x):
    "Une reponse a une question, ou un ordre bref : inutile d'attendre la suite."
    from claudia import reflexes
    return reflexes.reponse(x) is not None or bool(re.fullmatch(r'(?:stop|arrete|silence|tais toi|chut|annule)', reflexes.plat(x)))


def main():
    if client.demande('/api/etat', delai=5) is None:
        raise SystemExit(tr("Le cœur de Claudia n'est pas lancé : « claudia demarrer ».", 'The Claudia core is not running: "claudia start".'))
    s = Service()
    s.demarre()
    while True:
        time.sleep(3600)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

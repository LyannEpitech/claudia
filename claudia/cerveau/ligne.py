"""La conversation : une question part a la session Claude du projet actif, chaque phrase est dite des qu'elle est ecrite.

La session s'ouvre d'avance, change avec le projet ou les reglages, et se renouvelle quand elle devient longue."""
import queue
import re
import threading
import time
from pathlib import Path

from claudia import config, extensions, projets
from claudia.cerveau import claude, consignes, droits, modeles
from claudia.cerveau.decoupe import Decoupe
from claudia.config import tr

# L'effort eleve compte comme un outil : Claude peut reflechir longtemps sans rien ecrire.
SILENCE_MAX, OUTIL_MAX = 90, 900   # secondes sans rien recevoir : pendant que Claude ecrit, pendant qu'un outil travaille
PATIENCE = 5                       # sans un mot apres ce delai, Claudia dit qu'elle reflechit
TOURS_MAX = 40                     # au-dela, une session neuve : une longue conversation ralentit et coute plus
ESSAIS = (0, 3, 15, 60, 300)
RAISONS = {
    'connexion': ("Je ne suis pas connectée à ton compte Claude. Lance « claude auth login » dans un terminal.", 'I am not signed in to your Claude account. Run "claude auth login" in a terminal.'),
    'limite': ("La limite d'usage de ton abonnement Claude est atteinte.", 'Your Claude plan has reached its usage limit.'),
    'absent': ("Claude Code n'est pas installé sur ce PC. Le dashboard explique comment faire.", 'Claude Code is not installed on this PC. The dashboard explains how.'),
    'modele': ("Le modèle choisi n'est pas disponible. Prends-en un autre dans les réglages.", 'The chosen model is not available. Pick another one in the settings.'),
    'panne': ('Je n\'arrive pas à joindre Claude. Ta phrase est gardée dans la conversation.', 'I cannot reach Claude. Your sentence is kept in the conversation.'),
}


class Activite:
    "Note chaque outil utilise : ce qu'il a fait, qui l'a permis, et s'il a reussi."

    def __init__(self, base, bus, origine, projet):
        self.base, self.bus, self.origine, self.projet, self.L = base, bus, origine, projet, {}

    def recoit(self, quoi, x):
        if quoi == 'usage':
            n, d = x['nom'], x['entree']
            i = self.base.ajoute('activite', t=time.time(), origine=self.origine, projet=self.projet, outil=n, resume=droits.resume(n, d), detail=droits.allege(d) if n in droits.EDITEURS or n == 'Bash' else None, decision='auto')
            self.L[x['id']] = i
            self._montre(i)
        elif quoi == 'decision' and x['id'] in self.L:
            self.base.change('activite', self.L[x['id']], decision=x['decision'])
        elif quoi == 'retour' and x['id'] in self.L:
            i = self.L.pop(x['id'])
            self.base.change('activite', i, ok=int(x['ok']))
            self._montre(i)

    def _montre(self, i):
        for a in self.base.lis('select * from activite where id=?', i):
            self.bus.dit('activite', _role='page', **a)


class Ligne:
    def __init__(self, coeur, fabrique=None):
        self.c, self.log = coeur, coeur.log
        self.fabrique = fabrique or self._session
        self.s, self.signature, self.numero, self.occupe, self.echecs, self.prochain = None, None, 0, False, 0, 0
        self.verrou, self.Q, self.mesures, self.raison = threading.Lock(), queue.Queue(), [], None

    # --- vie de la session
    def demarre(self):
        threading.Thread(target=self._boucle, daemon=True).start()
        self.prepare()

    def prepare(self):
        "Ouvre la bonne session d'avance, si rien n'est en cours."
        self.Q.put(('ouvre', None, 0, ()))

    def dossier(self):
        p = projets.actif()
        if p:
            return p
        d = Path(config.chemin('espace'))
        d.mkdir(exist_ok=True)
        return d

    def _signature(self):
        "Ce qui oblige a ouvrir une autre session."
        d = self.dossier()
        return str(d), config.lis('modele'), config.lis('effort'), config.lis('permission') == 'lecture', config.lis('garde'), config.langue(), tuple(config.lis('mcp')), extensions.empreinte(), consignes.memoire()

    def _session(self, dossier):
        exe = claude.programme()
        if not exe:
            raise FileNotFoundError('absent')
        cmd = claude.commande(exe, consignes.consignes(dossier), config.lis('modele'), modeles.effort(config.lis('modele'), config.lis('effort')), 'conversation')
        return claude.Session(dossier, cmd, lambda o, d, r: self.c.droits.juge(o, d, dossier, 'conversation', r), self.log, self.c.droits.annule)

    def _ouvre(self):
        g = self._signature()
        if self.s and self.s.vivante() and g == self.signature:
            return True
        if self.s:
            self.s.ferme()
            self.s = None
        if g == self.signature and time.time() < self.prochain:
            return False  # avec d'autres reglages, on retente tout de suite
        self.signature = g
        try:
            self.s = self.fabrique(self.dossier())
            return True
        except Exception as e:
            self._tombe('absent' if 'absent' in str(e) else repr(e))
            return False

    def _tombe(self, raison):
        self.log(f'erreur ligne : {raison}')
        if self.s:
            self.s.ferme()
        self.s = None
        self.echecs += 1
        self.prochain = time.time() + ESSAIS[min(self.echecs, len(ESSAIS) - 1)]
        x = raison.lower()
        self.raison = 'absent' if raison == 'absent' else 'connexion' if 'login' in x or 'authenticat' in x else 'modele' if 'selected model' in x or 'support this model' in x else 'limite' if 'limit' in x else 'panne'
        self.c.dit_etat()

    # --- questions
    def demande(self, question, genre='VOIX', images=()):
        with self.verrou:
            self.numero += 1
            n = self.numero
        self._coupe()
        self.Q.put((genre, question, n, images))

    def tais_toi(self):
        "Arrete la reponse et le travail en cours. Renvoie Vrai s'il y en avait un."
        with self.verrou:
            self.numero += 1
        return self._coupe()

    def _coupe(self):
        if self.occupe and self.s:
            try:
                self.s.interrompt()
            except (OSError, ValueError):
                pass
            return True
        return False

    def _boucle(self):
        while True:
            genre, question, n, images = self.Q.get()
            if genre == 'fin':
                break
            try:
                if genre == 'ouvre':
                    if self.Q.empty():
                        self._ouvre()
                    continue
                if n != self.numero:
                    continue  # une question plus recente attend
                self.occupe = True
                self.c.dit_etat()
                self._tour(genre, question, n, images)
            except Exception as e:
                self._tombe(repr(e))
                if n == self.numero and genre != 'ouvre':
                    self._excuse()
            finally:
                if self.occupe:
                    self.occupe = False
                    self.c.dit_etat()
            if self.s and self.s.tours >= TOURS_MAX and self.Q.empty():
                self.log('session neuve')
                self.signature = None
                self._ouvre()

    def ferme(self):
        self.tais_toi()
        self.Q.put(('fin', None, 0, ()))
        if self.s:
            self.s.ferme()

    def _excuse(self):
        x = tr(*RAISONS[self.raison or 'panne'])
        self.c.note('claudia', x)
        self.c.dire(x)

    def _message(self, genre, question):
        p = projets.actif()
        x = [f"{'VOIX' if genre == 'VOIX' else 'ÉCRIT'}: {question}", consignes.situation(p, [e for e in self.c.executions.L.values() if p is None or e.projet == p], self.c.taches.recentes())]
        if self.s.tours == 0:
            L = self.c.echanges(9)[:-1]  # la question elle-meme vient d'etre notee
            if L:
                x.append('DERNIERS ÉCHANGES\n' + consignes.en_clair(L))
        return '\n'.join(x)

    def _tour(self, genre, question, n, images):
        if not self._ouvre():
            return self._excuse()
        t0, premier, d, dits, ecrit, travail = time.time(), None, Decoupe(), [], [], set()
        while not self.s.file.empty():  # restes d'un tour interrompu
            if self.s.file.get_nowait()[0] == 'mort':
                raise RuntimeError('la session Claude s\'est arretee')
        s, act = self.s, Activite(self.c.base, self.c.bus, 'conversation', str(projets.actif() or ''))
        vu = ''
        if not images:
            images, vu = self.c.regarde(question)
        s.demande(self._message(genre, question) + vu, images)
        outils, long = 0, config.lis('effort') in ('high', 'xhigh', 'max')

        def parle(phrases):
            nonlocal premier
            for x in phrases:
                if n == self.numero:
                    if premier is None:
                        premier = time.time() - t0
                    dits.append(x)
                    self.c.dire(x)

        while True:
            occupe = travail or self.c.droits.en_attente('conversation')
            patiente = genre == 'VOIX' and not dits and not occupe and n == self.numero
            try:
                quoi, x = s.file.get(timeout=PATIENCE if patiente else OUTIL_MAX if occupe or long else SILENCE_MAX)
            except queue.Empty:
                if patiente:
                    parle([tr('Je réfléchis.', 'Let me think.')])
                    continue
                raise TimeoutError('pas de reponse de Claude') from None
            if quoi == 'texte':
                ecrit.append(x)
                if n == self.numero:
                    self.c.bus.dit('morceau', _role='page', n=n, texte=x)
                parle(d.ajoute(x))
            elif quoi == 'outil':
                parle(d.fin())
                outils += 1
                travail.add(x['id'])
                if not dits and genre == 'VOIX' and not x['nom'].startswith('mcp__claudia__') and not self.c.droits.en_attente('conversation'):
                    parle([tr('Je regarde.', 'Let me check.')])
                self.c.bus.dit('outil', nom=x['nom'])
            elif quoi in ('usage', 'decision', 'retour'):
                act.recoit(quoi, x)
                if quoi == 'retour':
                    travail.discard(x['id'])
            elif quoi == 'message':
                parle(d.fin())
                ecrit.append('\n\n')
            elif quoi == 'mort':
                raise RuntimeError(f"la session Claude s'est arretee, {x}")
            elif quoi == 'fin':
                break
        parle(d.fin())
        duree, coupe = time.time() - t0, n != self.numero
        self.mesures = self.mesures[-49:] + [(premier, duree, outils)]
        self.log(f"premiere phrase {'-' if premier is None else f'{premier:.1f} s'}, tour {duree:.1f} s, outils {outils}{' (interrompu)' if coupe else ''}")
        if x.get('is_error') and not coupe:
            self._tombe(str(x.get('result') or x.get('subtype') or '')[:200])
            return self._excuse()
        texte = re.sub(r'\n{3,}', '\n\n', ''.join(ecrit)).strip()
        if texte:
            self.c.note('claudia', texte + (tr(' (interrompue)', ' (interrupted)') if coupe else ''))
        f = d.fiche()
        if f and not coupe:
            self.c.fiche(*f)
        self.echecs, self.raison = 0, None

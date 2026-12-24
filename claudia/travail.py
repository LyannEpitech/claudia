"""Une tache de fond, dans son propre programme : « python -m claudia.travail 12 base.db ».

Elle ne depend ni du coeur, ni du dashboard. Elle note dans la base ou elle en est, y pose ses questions et y lit les reponses ;
le coeur, quand il tourne, montre tout cela a la personne. Sans lui, une question attend son retour."""
import os
import queue
import signal
import sys
import threading
import time
import uuid
from pathlib import Path

from claudia import config, systeme
from claudia.base import Base
from claudia.cerveau import claude, consignes
from claudia.cerveau.droits import Droits
from claudia.cerveau.ligne import OUTIL_MAX, Activite
from claudia.config import tr

PAS = .25  # secondes entre deux regards sur la base


class Muet:
    def dit(self, *a, **k):
        pass


class DroitsTache(Droits):
    "Memes regles que la conversation, mais une question passe par la base."

    def __init__(self, base, tache, previens):
        super().__init__(Muet())
        self.base, self.tache, self.previens, self.R = base, tache, previens, {}

    def pose(self, outil, d, dossier, origine, repond, grave=None):
        with self.verrou:
            i = self.base.ajoute('accords', tache=self.tache, t=time.time(), outil=outil, entree=d)
            self.R[i] = repond
        self.previens(tr('Une tâche attend ton accord', 'A task needs your permission'), tr('Ouvre Claudia pour répondre.', 'Open Claudia to answer.'))
        return i

    def annule(self, i):
        with self.verrou:
            if self.R.pop(i, None):
                self.base.change('accords', i, annule=1)

    def releve(self):
        "Transmet a Claude les reponses arrivees."
        with self.verrou:
            L = [(a, self.R.pop(a['id'])) for a in self.base.lis('select id,reponse,raison from accords where tache=? and reponse is not null', self.tache) if a['id'] in self.R] if self.R else []
        for a, repond in L:
            repond(bool(a['reponse']), a['raison'] or '', 'accord' if a['reponse'] else 'refus')


def ouvre(x, reprise, juge, annule, journal):
    "La vraie session Claude Code. Elle garde sa memoire sur le disque, pour pouvoir reprendre."
    exe = claude.programme()
    if not exe:
        raise ValueError(tr("Claude Code n'est pas installé.", 'Claude Code is not installed.'))
    origine = f"tache {x['id']}"
    return claude.Session(x['projet'], claude.commande(exe, consignes.consignes(x['projet'], tache=True), x['modele'], x['effort'], origine, x['session'], reprise), juge, journal, annule)


class Travail:
    def __init__(self, base, i, ouvre=ouvre, journal=lambda m: None, previens=lambda titre, texte: None):
        self.base, self.i, self.ouvre, self.journal, self.previens, self.coupe = base, i, ouvre, journal, previens, False
        self.x = base.lis('select * from taches where id=?', i)[0]
        self.droits = DroitsTache(base, i, previens)

    def _change(self, **k):
        self.base.change('taches', self.i, **k)

    def _session(self, reprise):
        if not reprise:
            self.x['session'] = str(uuid.uuid4())
            self._change(session=self.x['session'])
        d, o = Path(self.x['projet']), f'tache {self.i}'
        return self.ouvre(self.x, reprise, lambda outil, e, r: self.droits.juge(outil, e, d, o, r), self.droits.annule, self.journal)

    def _depart(self, memoire):
        "Ce qui est demande a Claude. memoire : il se souvient deja de la tache."
        x = self.x
        if x['reprise'] is None:
            return x['consigne']
        L = [] if memoire else [x['consigne']]
        L += [tr("Cette tâche a été coupée en route, puis la personne a demandé de la reprendre. Regarde d'abord où elle en est vraiment (fichiers, Git) : une action a pu être coupée au milieu. Ne refais pas ce qui est fait, et va au bout de la consigne.",
                 'This task was cut short, and the person asked to resume it. First check where it really stands (files, Git): an action may have been cut halfway. Do not redo what is done, and complete the instructions.')]
        if not memoire:
            A = self.base.lis("select outil,resume,decision,ok from activite where origine=? and t>=? order by id desc limit 60", f'tache {self.i}', x['t'])
            L += [tr('Actions déjà faites, la plus récente en dernier :', 'Actions already taken, latest last:') + '\n' + '\n'.join(f"- {a['outil']} {a['resume'][:200]}{' (refusé)' if a['decision'] == 'refus' else ' (échec)' if a['ok'] == 0 else ' (peut-être coupée)' if a['ok'] is None else ''}" for a in reversed(A))] if A else []
            L += [tr('Tes derniers mots avant la coupure :', 'Your last words before the cut:') + '\n' + x['dit'][-3000:]] if x['dit'] else []
        L += [tr('La personne ajoute : ', 'The person adds: ') + x['reprise']] if x['reprise'].strip() else []
        return '\n\n'.join(L)

    def mene(self):
        i, etat, texte, s, morceaux = self.i, 'finie', '', None, []
        act = Activite(self.base, Muet(), f'tache {i}', self.x['projet'])
        memoire = self.x['reprise'] is not None and bool(self.x['session'])
        self._change(pid=os.getpid())
        try:
            s = self._session(memoire)
            s.demande(self._depart(memoire))
            self._change(dit='')
            vu, regard, note, recu, neuf = time.monotonic(), 0, 0, False, {}
            while True:
                try:
                    quoi, e = s.file.get(timeout=PAS)
                    vu = time.monotonic()
                except queue.Empty:
                    quoi, e = None, None
                t = time.monotonic()
                if self.coupe:
                    raise InterruptedError
                if t - regard >= PAS:
                    regard = t
                    self.droits.releve()
                    stop = self.base.lis('select stop from taches where id=?', i)
                    if not stop or stop[0]['stop']:
                        self.coupe = not stop or stop[0]['stop'] == 2
                        raise InterruptedError
                    if neuf and t - note >= .5:
                        note = t
                        self._change(**neuf)
                        neuf = {}
                if quoi is None:
                    if self.droits.R:
                        vu = t  # c'est la personne qu'on attend, pas Claude
                    elif t - vu > OUTIL_MAX:
                        raise TimeoutError(tr('Claude ne répond plus.', 'Claude stopped answering.'))
                elif quoi == 'texte':
                    recu = True
                    morceaux.append(e)
                    neuf['dit'] = ''.join(morceaux)[-20000:]
                elif quoi == 'usage':
                    recu, morceaux = True, []  # seul compte le dernier message
                    act.recoit(quoi, e)
                    neuf['etape'] = f"{e['nom'].rsplit('__', 1)[-1]} {str(e['entree'].get('description') or e['entree'].get('file_path') or e['entree'].get('pattern') or e['entree'].get('query') or '')[-80:]}".strip()
                elif quoi in ('decision', 'retour'):
                    act.recoit(quoi, e)
                elif quoi == 'mort' or quoi == 'fin' and e.get('is_error') and 'No conversation found' in str(e):
                    if memoire and not recu:  # Claude Code a oublie cette session : on repart du recit de ce qui a ete fait
                        self.journal(f'tache {i} : session oubliee, reprise sans elle')
                        s.ferme()
                        memoire = False
                        s = self._session(False)
                        s.demande(self._depart(False))
                        continue
                    if quoi == 'mort' and e in ('code 143', 'code -15', 'code 137', 'code -9', 'code 130'):  # tue de l'exterieur : fermeture de session, extinction
                        self.coupe = True
                        raise InterruptedError
                    raise RuntimeError(str(e)[:300])
                elif quoi == 'fin':
                    texte = ''.join(morceaux).strip() or str(e.get('result') or '')
                    etat = 'echec' if e.get('is_error') else 'finie'
                    break
        except InterruptedError:
            etat = 'interrompue' if self.coupe else 'arretee'
        except Exception as z:
            etat, texte = 'echec', str(z)[:300]
            self.journal(f'erreur tache {i} : {z!r}')
        if s:
            s.ferme()
        self.base.execute('update accords set annule=1 where tache=? and reponse is null', i)
        self._change(fin=time.time(), etat=etat, resultat=texte, etape='', **({'dit': ''.join(morceaux)[-20000:]} if morceaux else {}))
        return etat, texte


def main():
    from claudia import client
    journal = config.journal('travail')
    base = Base(sys.argv[2], coeur=False)

    def previens(titre, texte):
        "Quand le coeur n'est pas la pour le dire."
        if not os.environ.get('CLAUDIA_MUET'):
            threading.Thread(target=lambda: client.demande('/api/etat', delai=3) or systeme.notifie(titre, texte), daemon=False).start()
    try:
        w = Travail(base, int(sys.argv[1]), journal=journal, previens=previens)
    except Exception as e:
        journal(f'erreur tache {sys.argv[1:]} : {e!r}')
        raise

    def coupe(*_):
        w.coupe = True
    signal.signal(signal.SIGTERM, coupe)
    if not systeme.WINDOWS:
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    etat, texte = w.mene()
    if etat in ('finie', 'echec'):
        nom = Path(w.x['projet']).name
        previens(tr(f'Tâche finie sur {nom}', f'Task done on {nom}') if etat == 'finie' else tr(f'La tâche sur {nom} a échoué', f'The task on {nom} failed'), texte[:200])


if __name__ == '__main__':
    main()

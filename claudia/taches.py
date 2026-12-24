"""Taches de fond : une session Claude a part, qui travaille pendant que la conversation reste libre. Une seule par projet."""
import queue
import threading
import time
from pathlib import Path

from claudia import config
from claudia.cerveau import claude, consignes, modeles
from claudia.cerveau.decoupe import Decoupe
from claudia.cerveau.ligne import OUTIL_MAX, Activite
from claudia.config import tr

EN_MEME_TEMPS = 3


class Taches:
    def __init__(self, coeur, fabrique=None):
        self.c, self.fabrique, self.L, self.verrou = coeur, fabrique or self._session, {}, threading.RLock()

    def _session(self, dossier, origine):
        exe = claude.programme()
        if not exe:
            raise ValueError(tr("Claude Code n'est pas installé.", 'Claude Code is not installed.'))
        cmd = claude.commande(exe, consignes.consignes(dossier, tache=True), config.lis('modele_taches'), modeles.effort(config.lis('modele_taches'), config.lis('effort_taches')), origine)
        return claude.Session(dossier, cmd, lambda o, d, r: self.c.droits.juge(o, d, dossier, origine, r), self.c.log, self.c.droits.annule)

    def lance(self, consigne, dossier):
        consigne, dossier = consigne.strip(), Path(dossier)
        if not consigne:
            raise ValueError(tr('Tâche vide.', 'Empty task.'))
        with self.verrou:
            if any(t['dossier'] == dossier for t in self.L.values()):
                raise ValueError(tr(f'Une tâche travaille déjà sur {dossier.name}. Attends sa fin ou arrête-la.', f'A task is already working on {dossier.name}. Wait for it or stop it.'))
            if len(self.L) >= EN_MEME_TEMPS:
                raise ValueError(tr(f'{EN_MEME_TEMPS} tâches tournent déjà.', f'{EN_MEME_TEMPS} tasks are already running.'))
            i = self.c.base.ajoute('taches', t=time.time(), projet=str(dossier), consigne=consigne, etat='en cours')
            t = self.L[i] = {'id': i, 'dossier': dossier, 'consigne': consigne, 'arret': False, 's': None, 'etape': '', 'dit': ''}
        self._montre(i)
        threading.Thread(target=self._mene, args=(t,), daemon=True).start()
        return i

    def _montre(self, i):
        for t in self.c.base.lis('select * from taches where id=?', i):
            self.c.bus.dit('tache', **t, etape=(self.L.get(i) or {}).get('etape', ''))

    def _mene(self, t):
        i, etat, texte, dernier = t['id'], 'finie', '', 0
        origine = f'tache {i}'
        act = Activite(self.c.base, self.c.bus, origine, str(t['dossier']))
        try:
            s = t['s'] = self.fabrique(t['dossier'], origine)
            if t['arret']:
                raise InterruptedError
            s.demande(t['consigne'])
            morceaux = []
            while True:
                quoi, x = s.file.get(timeout=OUTIL_MAX)
                if quoi == 'texte':
                    morceaux.append(x)
                    t['dit'] = ''.join(morceaux)
                elif quoi == 'usage':
                    act.recoit(quoi, x)
                    morceaux = []  # seul compte le dernier message
                    t['etape'] = f"{x['nom'].rsplit('__', 1)[-1]} {str(x['entree'].get('file_path') or x['entree'].get('description') or x['entree'].get('pattern') or '')[-80:]}".strip()
                    if time.time() - dernier > .5:
                        dernier = time.time()
                        self._montre(i)
                elif quoi in ('decision', 'retour'):
                    act.recoit(quoi, x)
                elif quoi == 'mort':
                    raise RuntimeError(x)
                elif quoi == 'fin':
                    texte = ''.join(morceaux).strip() or str(x.get('result') or '')
                    if x.get('is_error'):
                        etat = 'echec'
                    break
        except InterruptedError:
            pass
        except queue.Empty:
            etat, texte = 'echec', tr('Claude ne répond plus.', 'Claude stopped answering.')
        except Exception as e:
            etat, texte = 'echec', texte or str(e)[:300]
            self.c.log(f'erreur tache {i} : {e!r}')
        if t['arret']:
            etat = 'arretee'
        if t['s']:
            t['s'].ferme()
        with self.verrou:
            self.L.pop(i, None)
        self.c.base.change('taches', i, fin=time.time(), etat=etat, resultat=texte)
        self._montre(i)
        if etat == 'arretee':
            return
        d = Decoupe()
        P = d.ajoute(texte) + d.fin()
        nom = t['dossier'].name
        debut = tr(f'Tâche finie sur {nom}. ', f'Task done on {nom}. ') if etat == 'finie' else tr(f'La tâche sur {nom} a échoué. ', f'The task on {nom} failed. ')
        self.c.note('claudia', debut + texte)
        self.c.dire(debut + (P[0] if P else ''), coupe=False)
        self.c.notifie(debut.strip(), P[0] if P else '')
        if etat == 'finie' and d.fiche():
            self.c.fiche(*d.fiche())

    def detail(self, i):
        "Tout sur une tache : consigne entiere, ce qu'elle a fait, ce qu'elle dit, ce qu'elle attend, son compte rendu."
        L = self.c.base.lis('select * from taches where id=?', i)
        if not L:
            raise ValueError(tr(f'Aucune tâche {i}.', f'No task {i}.'))
        x, t = L[0], self.L.get(i) or {}
        A = self.c.base.lis('select id,t,outil,resume,decision,ok from activite where origine=? and t>=? order by id desc limit 300', f'tache {i}', x['t'])
        return {**x, 'etape': t.get('etape', ''), 'dit': t.get('dit', ''), 'attend': [f"{q['phrase']} {q['but']}".strip() for q in self.c.droits.en_attente(f'tache {i}')] if t else [], 'actions': A[::-1]}

    def arrete(self, i):
        t = self.L.get(i)
        if t:
            t['arret'] = True
            if t['s']:
                t['s'].ferme()
        return bool(t)

    def recentes(self, n=3):
        return self.c.base.lis('select * from taches where fin is null or fin>? order by id desc limit ?', time.time() - 1800, n)

    def ferme(self):
        for i in list(self.L):
            self.arrete(i)

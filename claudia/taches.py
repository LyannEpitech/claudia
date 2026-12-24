"""Taches de fond, vues du coeur : il les lance, les suit dans la base, montre leurs questions et annonce leur fin.

Chacune travaille dans son propre programme (claudia.travail) : arreter ou relancer Claudia ne la coupe pas."""
import threading
import time
from pathlib import Path

from claudia import config, systeme
from claudia.cerveau import claude, modeles
from claudia.cerveau.decoupe import Decoupe
from claudia.config import tr
from claudia.travail import Travail

EN_MEME_TEMPS = 3
CHAMPS = 'id,t,fin,projet,consigne,etat,resultat,etape,depart,avant'  # ce que voit le dashboard
REPRENABLES = ('arretee', 'interrompue', 'echec')


def duree(x):
    "Temps de travail, sans les pauses entre une coupure et une reprise."
    return (x['avant'] or 0) + max(0, (x['fin'] or time.time()) - (x['depart'] or x['t']))


class Taches:
    def __init__(self, coeur, ouvre=None):
        "ouvre : pour les essais, une autre facon d'ouvrir Claude ; la tache reste alors dans ce programme."
        self.c, self.base, self.ouvre, self.L, self.verrou = coeur, coeur.base, ouvre, {}, threading.RLock()
        self.poses, self.vues, self.reveil, self.fini, self.fils = {}, {}, threading.Event(), False, None

    def demarre(self):
        "Retrouve ce qui a continue, ou s'est termine, sans le coeur."
        with self.verrou:
            for x in self.base.lis('select * from taches where fin is null'):
                if (x['pid'] and systeme.vivant(x['pid'], 'claudia.travail') or not x['pid'] and time.time() - (x['depart'] or 0) < 30):
                    self._suit(x)
                else:
                    self._perdue(x)
                    self.base.change('taches', x['id'], dite=0)
        absentes = self.base.lis('select * from taches where fin is not null and dite=0')
        if absentes:
            threading.Thread(target=self._annonce_absentes, args=(absentes,), daemon=True).start()
        self._veille()

    def _veille(self):
        if not self.fils:
            self.fils = threading.Thread(target=self._boucle, daemon=True)
            self.fils.start()
        self.reveil.set()

    def _suit(self, x):
        self.L[x['id']] = {'id': x['id'], 'dossier': Path(x['projet']), 'etape': x['etape'] or '', 'marque': None, 'stop': bool(x['stop']), 'controle': time.monotonic()}

    # --- lancer, reprendre, arreter
    def _libre(self, dossier):
        if any(t['dossier'] == dossier for t in self.L.values()):
            raise ValueError(tr(f'Une tâche travaille déjà sur {dossier.name}. Attends sa fin ou arrête-la.', f'A task is already working on {dossier.name}. Wait for it or stop it.'))
        if len(self.L) >= EN_MEME_TEMPS:
            raise ValueError(tr(f'{EN_MEME_TEMPS} tâches tournent déjà.', f'{EN_MEME_TEMPS} tasks are already running.'))
        if not self.ouvre and not claude.programme():
            raise ValueError(tr("Claude Code n'est pas installé.", 'Claude Code is not installed.'))

    def _choix(self):
        m = config.lis('modele_taches')
        return {'modele': m, 'effort': modeles.effort(m, config.lis('effort_taches'))}

    def lance(self, consigne, dossier):
        consigne, dossier = consigne.strip(), Path(dossier)
        if not consigne:
            raise ValueError(tr('Tâche vide.', 'Empty task.'))
        with self.verrou:
            self._libre(dossier)
            t = time.time()
            i = self.base.ajoute('taches', t=t, depart=t, avant=0, projet=str(dossier), consigne=consigne, etat='en cours', dite=0, stop=0, etape='', dit='', **self._choix())
            self._demarre(i)
        return i

    def reprend(self, i, ajout=''):
        "Reprend une tache coupee la ou elle en etait. ajout : une precision de la personne."
        with self.verrou:
            L = self.base.lis('select * from taches where id=?', i)
            if not L:
                raise ValueError(tr(f'Aucune tâche {i}.', f'No task {i}.'))
            x = L[0]
            if x['etat'] not in REPRENABLES:
                raise ValueError(tr('Cette tâche tourne déjà.', 'This task is already running.') if x['etat'] == 'en cours' else tr('Cette tâche est finie : lances-en une nouvelle.', 'This task is done: start a new one.'))
            if not Path(x['projet']).is_dir():
                raise ValueError(tr("Le dossier de cette tâche n'existe plus.", 'The folder of this task no longer exists.'))
            self._libre(Path(x['projet']))
            self.base.change('taches', i, etat='en cours', avant=duree(x), depart=time.time(), fin=None, resultat=None, pid=None, stop=0, dite=0, etape='', reprise=ajout.strip()[:5000], **self._choix())
            self._demarre(i)
        return i

    def _demarre(self, i):
        self._suit(self.base.lis('select * from taches where id=?', i)[0])
        if self.ouvre:
            threading.Thread(target=Travail(self.base, i, self.ouvre, self.c.log).mene, daemon=True).start()
        elif not systeme.lance_orphelin(['-m', 'claudia.travail', str(i), self.base.fichier], config.RACINE, config.chemin('travail.sortie.log')):
            self.base.change('taches', i, fin=time.time(), etat='echec', resultat=tr("La tâche n'a pas pu démarrer.", 'The task could not start.'))
        self._veille()

    def arrete(self, i):
        t = self.L.get(i)
        if not t or t['stop']:
            return False
        t['stop'] = True
        self.base.change('taches', i, stop=1)
        for q in self.c.droits.en_attente(f'tache {i}'):
            self.c.droits.annule(q['id'])
        if not self.ouvre:
            threading.Thread(target=self._force, args=(i,), daemon=True).start()
        return True

    def _force(self, i, etat='arretee', delai=8):
        force(self.base, i, etat, delai)

    # --- suivre
    def _boucle(self):
        while not self.fini:
            if not self.L:
                self.reveil.wait()
                self.reveil.clear()
            try:
                self._regarde()
            except Exception as e:
                self.c.log(f'erreur suivi des taches : {e!r}')
            time.sleep(.3)

    def _regarde(self):
        for i, t in list(self.L.items()):
            L = self.base.lis(f'select {CHAMPS},pid from taches where id=?', i)
            if not L:
                self.L.pop(i, None)
                continue
            x = L[0]
            self._activite(i, x)
            self._questions(i, t)
            marque = x['etat'], x['etape'], x['fin'], x['depart']
            if marque != t['marque']:
                t['marque'], t['etape'] = marque, x['etape'] or ''
                if x['fin']:
                    with self.verrou:
                        self.L.pop(i, None)
                    self.vues.pop(i, None)
                self._montre(x)
                if x['fin']:
                    self.c.dit_etat()
                    self._annonce(x)
            elif not self.ouvre and time.monotonic() - t['controle'] > 3:
                t['controle'] = time.monotonic()
                if not systeme.semble_vivant(x['pid']) if x['pid'] else time.time() - (x['depart'] or 0) > 30:
                    self._perdue(x)

    def _perdue(self, x):
        "Son programme a disparu sans rien noter : PC eteint, arret force."
        a = self.base.lis('select max(t) as t from activite where origine=?', f"tache {x['id']}")[0]['t']
        self.base.execute("update taches set etat='interrompue', etape='', fin=? where id=? and fin is null", max(a or 0, x['depart'] or x['t']), x['id'])
        self.base.execute('update accords set annule=1 where tache=? and reponse is null', x['id'])

    def _montre(self, x):
        self.c.bus.dit('tache', **{k: x[k] for k in CHAMPS.split(',')})

    def _activite(self, i, x):
        "Les actions nouvelles ou changees partent vers le dashboard."
        vues = self.vues.setdefault(i, {})
        for a in reversed(self.base.lis('select * from activite where origine=? and t>=? order by id desc limit 40', f'tache {i}', x['depart'] or x['t'])):
            m = a['decision'], a['ok']
            if vues.get(a['id']) != m:
                vues[a['id']] = m
                self.c.bus.dit('activite', _role='page', **a)

    def _questions(self, i, t):
        for a in self.base.lis('select * from accords where tache=? and reponse is null', i):
            n = a['id']
            if a['annule']:
                if n in self.poses:
                    self.c.droits.annule(self.poses.pop(n))
            elif n not in self.poses:
                def repond(accord, raison, decision, n=n):
                    self.poses.pop(n, None)
                    self.base.change('accords', n, reponse=int(accord), raison=raison)
                self.poses[n] = None
                q = self.c.droits.juge(a['outil'], a['entree'] or {}, t['dossier'], f'tache {i}', repond)  # les reglages ont pu changer depuis : la question ne se pose peut-etre plus
                if n in self.poses:
                    self.poses[n] = q
        for n in [n for n, q in self.poses.items() if q is not None and not self.base.lis('select 1 from accords where id=? and annule=0', n)]:
            self.c.droits.annule(self.poses.pop(n))

    # --- dire
    def _annonce_absentes(self, L):
        fin = time.time() + 25
        while not self.c.bus.presents('voix') and time.time() < fin and not self.fini:
            time.sleep(.5)
        for x in L:
            self._annonce(x)

    def _annonce(self, x):
        self.base.change('taches', x['id'], dite=1)
        if x['etat'] == 'arretee':
            return
        nom, texte = Path(x['projet']).name, x['resultat'] or ''
        if x['etat'] == 'interrompue':
            debut, texte = tr(f'La tâche sur {nom} a été coupée. Dis « reprends la tâche » pour la continuer.', f'The task on {nom} was cut short. Say "resume the task" to continue it.'), ''
        else:
            debut = tr(f'Tâche finie sur {nom}. ', f'Task done on {nom}. ') if x['etat'] == 'finie' else tr(f'La tâche sur {nom} a échoué. ', f'The task on {nom} failed. ')
        d = Decoupe()
        P = d.ajoute(texte) + d.fin()
        self.c.note('claudia', debut + texte)
        self.c.dire((debut + (P[0] if P else '')).strip(), coupe=False)
        self.c.notifie(debut.strip(), P[0] if P else '')
        if x['etat'] == 'finie' and d.fiche():
            self.c.fiche(*d.fiche())

    def detail(self, i):
        "Tout sur une tache : consigne entiere, ce qu'elle a fait, ce qu'elle dit, ce qu'elle attend, son compte rendu."
        L = self.base.lis(f'select {CHAMPS},dit from taches where id=?', i)
        if not L:
            raise ValueError(tr(f'Aucune tâche {i}.', f'No task {i}.'))
        x = L[0]
        A = self.base.lis('select id,t,outil,resume,decision,ok from activite where origine=? and t>=? order by id desc limit 300', f'tache {i}', x['t'])
        return {**x, 'etape': x['etape'] or '', 'dit': x['dit'] or '', 'attend': [f"{q['phrase']} {q['but']}".strip() for q in self.c.droits.en_attente(f'tache {i}')], 'actions': A[::-1]}

    def liste(self, n=100):
        return self.base.lis(f'select {CHAMPS} from taches order by id desc limit ?', n)

    def reprenable(self):
        "La derniere tache coupee, ou None."
        L = self.base.lis(f"select {CHAMPS} from taches where etat in ('arretee','interrompue','echec') and projet not in (select projet from taches where fin is null) order by fin desc limit 1")
        return L[0] if L else None

    def recentes(self, n=3):
        return self.base.lis(f'select {CHAMPS} from taches where fin is null or fin>? order by id desc limit ?', time.time() - 1800, n)

    def ferme(self):
        "Le coeur s'arrete : les taches, elles, continuent."
        self.fini = True
        self.reveil.set()
        if self.ouvre:
            for i in list(self.L):
                self.base.change('taches', i, stop=1)


def force(base, i, etat, delai=8):
    "Laisse a une tache le temps de s'arreter proprement, puis arrete son programme."
    fin = time.time() + delai
    while time.time() < fin:
        L = base.lis('select fin,pid from taches where id=?', i)
        if not L or L[0]['fin']:
            return
        time.sleep(.2)
    if L[0]['pid'] and systeme.vivant(L[0]['pid'], 'claudia.travail'):
        systeme.tue(L[0]['pid'])
    base.execute('update taches set fin=?, etat=?, etape=\'\' where id=? and fin is null', time.time(), etat, i)


def en_cours():
    "Sans passer par le coeur : pour la commande « claudia »."
    from claudia.base import Base
    b = Base(coeur=False)
    return b, [x for x in b.lis('select id,projet,pid from taches where fin is null') if x['pid'] and systeme.vivant(x['pid'], 'claudia.travail')]


def coupe_tout():
    "Avant une mise a jour ou un retrait. Elles pourront reprendre."
    b, L = en_cours()
    for x in L:
        b.change('taches', x['id'], stop=2)
    for x in L:
        force(b, x['id'], 'interrompue')
    b.ferme()
    return len(L)

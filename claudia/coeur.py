"""Le coeur de Claudia : relie la voix, le dashboard, Claude, les projets, les rappels et les permissions. Un seul processus, une seule base."""
import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from claudia import __version__, config, extensions, installation, manuel, projets, reflexes, services, systeme
from claudia.base import Base
from claudia.bus import Bus
from claudia.cerveau import claude, consignes, modeles
from claudia.cerveau.droits import Droits
from claudia.cerveau.ligne import Ligne
from claudia.config import tr
from claudia.executions import Executions
from claudia.rappels import Rappels
from claudia.regard import PARLE_ECRAN, Regard
from claudia.taches import Taches, duree

VOIX_ETATS = ('demarre', 'coupe', 'ecoute', 'enregistre', 'transcrit', 'parle')


class Coeur:
    def __init__(self, base=None, fabrique=None, fabrique_tache=None):
        self.log, self.t0 = config.journal('coeur'), time.time()
        self.base, self.bus = Base(base), Bus()
        self.base.nettoie()
        self.voix, self.voix_t, self.dernier_dit, self.fiche_, self.connecte = 'coupe', 0, '', None, None
        self.droits = Droits(self.bus, self.demande_voix)
        self.executions = Executions(self.base, self.bus, self.annonce)
        self.taches = Taches(self, fabrique_tache)
        self.rappels = Rappels(self.base, self.bus, self.sonne)
        self.ligne = Ligne(self, fabrique)
        self.regard = Regard(self)
        self.installation, self.connexion = installation.Installation(self), installation.Connexion(self)

    def demarre(self):
        self.rappels.demarre()
        self.taches.demarre()
        self.ligne.demarre()
        threading.Thread(target=self.regle_regard, daemon=True).start()
        threading.Thread(target=self.verifie_compte, daemon=True).start()
        threading.Thread(target=projets.liste, daemon=True).start()

    def regle_regard(self):
        try:
            self.regard.reglage()
        except OSError as e:  # refuse, ou impossible ici : le reglage ne reste pas actif pour rien
            config.change(regard=False)
            self.reglages_changes()
            self.bus.dit('alerte', _role='page', texte=str(e))

    def ferme(self):
        self.regard.ferme()
        self.rappels.ferme()
        self.ligne.ferme()
        self.taches.ferme()
        self.executions.ferme()

    def verifie_compte(self):
        self.connecte = claude.connecte()
        self.dit_etat()

    # --- parler
    def dire(self, texte, coupe=False, permission=False):
        "Dit une phrase. coupe : arrete d'abord ce qui se dit."
        self.dernier_dit = texte
        if config.lis('voix') or permission:
            self.bus.dit('dire', _role='voix', texte=texte, coupe=coupe, permission=permission)
        self.bus.dit('phrase', texte=texte)

    def demande_voix(self, texte):
        self.dire(texte, permission=True)

    def annonce(self, texte):
        self.note('claudia', texte)
        self.dire(texte)

    def notifie(self, titre, texte):
        if not self.bus.presents('page'):
            systeme.notifie(titre, texte)

    def sonne(self, texte):
        self.bus.dit('sonne', texte=texte)
        self.annonce(tr('Rappel : ', 'Reminder: ') + texte)
        systeme.notifie(tr('Rappel', 'Reminder'), texte)

    def fiche(self, titre, lignes):
        self.fiche_ = {'titre': titre, 'lignes': lignes, 'fin': time.time() + (45 if len(lignes) < 2 else 180)}
        self.bus.dit('fiche', **self.fiche_)

    # --- conversation
    def note(self, qui, texte):
        e = {'t': time.time(), 'qui': qui, 'texte': texte, 'projet': str(projets.actif() or '')}
        self.bus.dit('echange', id=self.base.ajoute('echanges', **e), **e)

    def echanges(self, n=60, avant=None):
        return self.base.lis('select * from (select * from echanges where id<? order by id desc limit ?) order by id', avant or 1 << 60, min(int(n), 300))

    def entend(self, texte, genre='VOIX', images=()):
        "Une phrase de la personne, dite ou ecrite."
        texte = texte.strip()[:20000]
        if not texte and not images:
            return
        L = self.droits.en_attente()
        if L and not images:
            r = reflexes.reponse(texte)
            if r is not None:
                self.note('toi', texte)
                self.taire()
                self.droits.reponds(L[-1]['id'], r)
                return
        self.taire()
        self.note('toi', texte or tr('(image)', '(image)'))
        x = None if images else reflexes.reflexe(texte, self)
        if x is None:
            self.ligne.demande(texte or tr('Que vois-tu sur cette image ?', 'What do you see in this picture?'), genre, images)
        elif x:
            self.note('claudia', x)
            self.dire(x)

    def taire(self):
        self.bus.dit('taire')

    def arrete_tout(self):
        "« Stop » : la parole et la reponse en cours. Les taches de fond et les serveurs continuent."
        self.taire()
        return self.ligne.tais_toi()

    # --- actions
    def projet(self, p):
        p = Path(p).resolve() if p else None
        if p and not p.is_dir():
            raise ValueError(tr('Ce dossier n\'existe pas.', 'This folder does not exist.'))
        config.change(projet=str(p or ''))
        self.reglages_changes()

    def reglages_changes(self):
        self.bus.dit('reglages', **config.tout())
        self.ligne.prepare()
        self.dit_etat()

    def regle(self, **d):
        "Change des reglages, et fait ce qui va avec."
        avant = config.tout()
        config.change(**d)
        self.reglages_changes()
        if 'regard' in d:
            threading.Thread(target=self.regle_regard, daemon=True).start()
        if d.get('bulle', avant['bulle']) != avant['bulle'] and services.tourne('coeur'):
            threading.Thread(target=services.demarrer if d['bulle'] else services.arreter, args=(['bulle'], True), daemon=True).start()
        return config.tout()

    def oublie_conversation(self):
        with self.base.verrou:
            self.base.c.execute('delete from echanges')
            self.base.c.commit()
        self.ligne.signature = None
        self.ligne.prepare()
        self.bus.dit('oubli', _role='page')

    def relance(self):
        "Se relance entierement, une fois la reponse en cours finie et dite."
        L = [n for n in services.SERVICES if services.tourne(n)]
        if 'coeur' not in L:
            raise ValueError("impossible ici : le cœur n'a pas été lancé par « claudia demarrer »")

        def attend():
            fin, calme = time.time() + 40, 0
            while time.time() < fin and calme < 8:
                time.sleep(.25)
                calme = 0 if self.ligne.occupe or self.etat()['etat'] == 'parle' else calme + 1
            systeme.lance_orphelin(['-m', 'claudia', 'relancer', *L], config.RACINE, config.chemin('relance.sortie.log'))
        threading.Thread(target=attend, daemon=True).start()

    def note_ajoute(self, texte):
        i = self.base.ajoute('notes', t=time.time(), texte=texte[:5000], projet=str(projets.actif() or ''))
        self.bus.dit('notes', L=self.notes())
        return i

    def notes(self):
        return self.base.lis('select * from notes order by fait, id desc limit 500')

    def ouvre_dashboard(self, vue=''):
        "vue : une page, ou page/precision (« taches/12 », « aide/permissions »)."
        if self.bus.presents('page'):
            self.bus.dit('montre', _role='page', vue=vue)
            systeme.lance_detache(['-c', 'from claudia.__main__ import fenetre; fenetre(devant=True)'], cwd=config.RACINE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            systeme.lance_detache(['-m', 'claudia', 'ouvrir', *([vue] if vue else [])], cwd=config.RACINE)

    def ouvre_editeur(self, p, fichier=None):
        e = config.lis('editeur') or next((x for x in ('cursor', 'code', 'codium', 'zed', 'subl', 'idea', 'pycharm', 'webstorm') if shutil.which(x)), '')
        if not e:
            systeme.ouvre(str(fichier or p))
            return 'gestionnaire de fichiers'
        import shlex
        c = shlex.split(e, posix=not systeme.WINDOWS)
        c[0] = shutil.which(c[0]) or c[0]
        subprocess.Popen([*c, str(p), *([str(fichier)] if fichier else [])], **({'creationflags': systeme.SANS_FENETRE} if systeme.WINDOWS else {'start_new_session': True}), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return Path(c[0]).stem

    # --- etat
    def voix_dit(self, etat, detail=''):
        if etat not in VOIX_ETATS:
            raise ValueError(etat)
        self.voix, self.voix_t = etat, time.time()
        self.dit_etat(detail)

    def etat(self):
        v = self.voix if self.bus.presents('voix') else 'coupe'
        if v in ('parle', 'enregistre', 'transcrit', 'demarre'):
            m = v
        elif self.droits.en_attente():
            m = 'attend'
        elif self.ligne.occupe:
            m = 'reflechit'
        else:
            m = v
        a = projets.actif()
        return {'etat': m, 'occupe': self.ligne.occupe, 'voix': bool(self.bus.presents('voix')), 'projet': {'nom': a.name, 'chemin': str(a)} if a else None, 'panne': self.ligne.raison, 'connecte': self.connecte,
                'taches': len(self.taches.L), 'executions': len(self.executions.en_cours()), 'permission': config.lis('permission'), 'regard': self.regard.ouvert()}

    def dit_etat(self, detail=''):
        self.bus.dit('etat', **self.etat(), **({'detail': detail} if detail else {}))

    def tout(self):
        "Ce qu'il faut a une page qui s'ouvre."
        return {'version': __version__, 'langue': config.langue(), 'etat': self.etat(), 'reglages': config.tout(), 'echanges': self.echanges(), 'permissions': self.droits.en_attente(), 'rappels': self.rappels.liste(),
                'notes': self.notes(), 'executions': [e.fiche() for e in self.executions.L.values()], 'taches': self.liste_taches(), 'mesures': self.mesures()}

    def liste_taches(self):
        return self.taches.liste()

    def mesures(self):
        P = sorted(p for p, _, _ in self.ligne.mesures if p is not None)
        return {'n': len(P), 'mediane': P[len(P) // 2] if P else None}

    def activite(self, avant=None, n=100):
        return self.base.lis('select * from activite where id<? order by id desc limit ?', avant or 1 << 60, min(int(n), 300))

    def diagnostic(self):
        "Ce qui est pret et ce qui manque, avec quoi faire."
        import importlib.util
        exe = claude.programme()
        self.connecte = claude.connecte(exe)
        L = [{'nom': 'Claude Code', 'ok': bool(exe), 'detail': exe or '', 'faire': '' if exe else 'claudia installer claude', 'etape': 'claude'},
             {'nom': tr('Compte Claude', 'Claude account'), 'ok': bool(self.connecte), 'detail': '', 'faire': '' if self.connecte else 'claude auth login', 'compte': True}]
        for m, n in (('faster_whisper', tr('Reconnaissance vocale', 'Speech recognition')), ('piper_tts', tr('Synthèse vocale', 'Speech synthesis'))):
            ok = importlib.util.find_spec(m) is not None
            L.append({'nom': n, 'ok': ok, 'detail': m, 'faire': '' if ok else 'claudia installer dependances', 'etape': 'dependances'})
        v = config.fichier_voix()
        L.append({'nom': tr('Fichier de voix', 'Voice file'), 'ok': v.exists(), 'detail': v.name, 'faire': '' if v.exists() else 'claudia installer voix', 'etape': 'voix'})
        w = installation.modele_whisper()
        L.append({'nom': tr('Modèle de transcription', 'Transcription model'), 'ok': w, 'detail': 'whisper ' + config.lis('whisper'), 'faire': '' if w else 'claudia installer whisper', 'etape': 'whisper'})
        L.append({'nom': 'Git', 'ok': bool(shutil.which('git')), 'detail': shutil.which('git') or '', 'faire': '' if shutil.which('git') else 'https://git-scm.com', 'etape': 'git'})
        try:
            from claudia.voix import audio
            M = audio.micros()
        except Exception as e:
            self.log(f'micros : {e!r}')
            M = []
        L.append({'nom': 'Micro', 'ok': bool(M), 'detail': ', '.join(M[:3]), 'faire': '' if M else tr('Branche un micro', 'Plug in a microphone')})
        for x in L:
            if x.get('etape'):
                x.update(annonce=installation.annonce(x['etape']), mo=installation.ETAPES[x['etape']][1]())
        return {'L': L, 'installation': self.installation.x, 'micros': M, 'donnees': str(config.DONNEES), 'racines': [str(r) for r in config.racines()]}

    # --- outils de Claude (claudia.cerveau.outils les transmet ici)
    def outil(self, nom, a, origine='conversation'):
        f = getattr(self, 'o_' + nom, None)
        if not f:
            raise ValueError('outil inconnu')
        return f(origine=origine, **a)

    def _projet_de(self, origine):
        m = re.fullmatch(r'tache (\d+)', origine)
        t = self.taches.L.get(int(m[1])) if m else None
        return t['dossier'] if t else projets.actif()

    def _projet(self, nom, origine):
        p = projets.trouve(nom) if nom else self._projet_de(origine)
        if not p:
            raise ValueError(f'projet « {nom} » introuvable' if nom else 'aucun projet actif')
        return p

    def o_projets(self, origine):
        return '\n'.join(f"{f['nom']} | {f['chemin']} | {', '.join(f['langages']) or '?'}" + (f" | {f['git']['branche']}, {f['git']['modifies']} modifié(s)" if f['git'] else '') for f in projets.fiches(40)) or 'aucun projet trouvé'

    def o_projet_changer(self, origine, nom):
        if origine != 'conversation':
            raise ValueError('une tâche de fond reste sur son projet')
        p = self._projet(nom, origine)
        # la session courante finit sa reponse ; la suivante s'ouvrira dans le nouveau dossier
        self.projet(p)
        return f'projet actif : {p.name}, dans {p}. ' + projets.en_clair(p) + ' Termine ta réponse ici ; la suite se fera dans ce projet.'

    def o_projet_etat(self, origine, nom=''):
        p = self._projet(nom, origine)
        d = projets.detail(p)
        g = d['git'] or {}
        return json.dumps({'nom': d['nom'], 'langages': d['langages'], 'git': {**g, 'fichiers': g.get('fichiers', [])[:40]} if g else None, 'commandes': [c['nom'] for c in d['commandes']]}, ensure_ascii=False)

    def o_lancer(self, origine, commande, projet=''):
        e = self.executions.lance(self._projet(projet, origine), commande)
        return f"exécution {e.id} lancée : {e.fiche()['commande']}"

    def o_attendre(self, origine, id, secondes=120):
        fin = time.time() + min(max(1, secondes), 280)
        while time.time() < fin and (e := self.executions.L.get(id)) and e.fin is None:
            time.sleep(.1)
        r = self.executions.sortie(id, 120)
        return f"{r['verdict'] or 'encore en cours'}\n" + '\n'.join(r['lignes'])[-9000:]

    def o_arreter(self, origine, id):
        return 'arrêtée' if self.executions.arrete(id) else 'exécution inconnue'

    def o_tache(self, origine, consigne, projet=''):
        if origine != 'conversation':
            raise ValueError('une tâche de fond ne peut pas en lancer une autre')
        return f'tâche {self.taches.lance(consigne, self._projet(projet, origine))} lancée, le résultat sera dit à la fin'

    def _seule(self, origine):
        if origine != 'conversation':
            raise ValueError('une tâche de fond ne peut pas faire ça')

    def o_taches(self, origine, id=None):
        if id is None:
            return '\n'.join(f"{t['id']} | {Path(t['projet']).name} | {t['etat']}{' : ' + t['etape'] if t['etape'] else ''} | {time.strftime('%d/%m %H:%M', time.localtime(t['t']))}, {reflexes.en_mots(duree(t))} | {t['consigne'][:120]}" for t in self.liste_taches()[:20]) or 'aucune tâche'
        t = self.taches.detail(int(id))
        L = [f"tâche {t['id']} sur {Path(t['projet']).name} : {t['etat']}, commencée le {time.strftime('%d/%m à %H:%M', time.localtime(t['t']))}, durée {reflexes.en_mots(duree(t))}", 'CONSIGNE\n' + t['consigne'][:4000]]
        L += ['ATTEND UN ACCORD : ' + ' ; '.join(t['attend'])] if t['attend'] else []
        A = t['actions']
        L += [f"ACTIONS ({len(A)}{', les 60 dernières' if len(A) > 60 else ''})\n" + '\n'.join(f"{time.strftime('%H:%M:%S', time.localtime(a['t']))} {a['outil'].removeprefix('mcp__claudia__')} {a['resume'][:160]}{' [refusé]' if a['decision'] == 'refus' else ' [échec]' if a['ok'] == 0 else ' [en cours]' if a['ok'] is None and not t['fin'] else ''}" for a in A[-60:])] if A else []
        L += ['EN TRAIN DE DIRE\n' + t['dit'][-1500:]] if t['dit'] and not t['fin'] else []
        L += ['COMPTE RENDU\n' + t['resultat'][:8000]] if t['resultat'] else []
        return '\n\n'.join(L)

    def o_tache_arreter(self, origine, id):
        self._seule(origine)
        if not self.taches.arrete(int(id)):
            raise ValueError(f'la tâche {id} ne tourne pas')
        return 'arrêtée ; ses fichiers déjà modifiés restent tels quels'

    def o_tache_reprendre(self, origine, id, precision=''):
        self._seule(origine)
        self.taches.reprend(int(id), str(precision))
        return 'reprise là où elle en était ; le résultat sera dit à la fin'

    def o_executions(self, origine):
        return '\n'.join(f"{e['id']} | {Path(e['projet']).name} | {e['nom']} | {time.strftime('%d/%m %H:%M', time.localtime(e['t']))} | {e['verdict'] or 'tourne'}" for e in self.base.lis('select id,t,projet,nom,verdict from executions order by id desc limit 20')) or 'rien n\'a été lancé'

    def o_commande_projet(self, origine, nom, commande='', projet=''):
        self._seule(origine)
        p = self._projet(projet, origine)
        projets.garde_commande(p, nom.strip()[:40] or 'commande', commande.strip()[:1000])
        self.bus.dit('projets', _role='page')
        return f"commande « {nom} » {'gardée' if commande.strip() else 'retirée'} pour {p.name}"

    def o_documentation(self, origine, sujet=''):
        return manuel.repond(sujet)

    def o_reglages(self, origine):
        v = config.tout()
        L = [f"{n} = {json.dumps(v[n], ensure_ascii=False)} | {config.admis(n)} | {config.tr(*config.SENS[n])}" for n in config.CHOIX]
        return '\n'.join(L) + '\nMODÈLES\n' + '\n'.join(f"{m['valeur']} | {m['nom']} | effort : {', '.join(m['efforts']) or 'aucun'}" for m in modeles.liste())

    def o_regler(self, origine, nom, valeur):
        self._seule(origine)
        if nom == 'projet':
            raise ValueError('utilise projet_changer')
        x = config.comprend(nom, valeur)
        if nom in ('modele', 'modele_taches') and not modeles.fiche_de(x):
            m = modeles.trouve(x)
            if not m:
                raise ValueError('modèle inconnu : voir la fin de « reglages »')
            x = m['valeur']
        self.regle(**{nom: x})
        return f"{nom} = {json.dumps(x, ensure_ascii=False)}" + (' ; relance la voix (service) pour l\'appliquer' if nom in ('whisper', 'vocabulaire') else '')

    def o_etat(self, origine):
        e, d, m = self.etat(), self.diagnostic(), self.mesures()
        L = [f"Claudia {__version__}, en marche depuis {reflexes.en_mots(time.time() - self.t0)}", f"état : {e['etat']} ; projet actif : {(e['projet'] or {}).get('nom') or 'aucun'} ; mode {e['permission']} ; voit l'écran : {'oui' if e['regard'] else 'non'}",
             'programmes : ' + ', '.join(f"{n} {'en marche' if n == 'coeur' or self.bus.presents(n) else 'arrêté'}" for n in services.SERVICES), f"en cours : {e['taches']} tâche(s) de fond, {e['executions']} commande(s)"]
        L += [f"première phrase en {m['mediane']:.1f} s (médiane de {m['n']} réponses)"] if m['mediane'] else []
        L += ['CONTRÔLE'] + [f"{'prêt' if x['ok'] else 'MANQUE'} | {x['nom']} | {x['detail'] if x['ok'] else 'à faire : ' + x['faire']}" for x in d['L']] + ([f"panne de Claude : {e['panne']}"] if e['panne'] else [])
        E = config.erreurs()
        return '\n'.join(L + (['DERNIÈRES ERREURS DU JOURNAL (heure, programme ; peut-être anciennes)'] + E if E else []))

    def o_service(self, origine, nom, action):
        self._seule(origine)
        if nom == 'tout':
            if action != 'relancer':
                raise ValueError('pour tout arrêter, la personne lance « claudia arreter »')
            self.relance()
            return 'relance dès que ta réponse est dite'
        if nom not in ('voix', 'bulle') or action not in ('demarrer', 'arreter', 'relancer'):
            raise ValueError('service ou action inconnus')
        if action != 'demarrer':
            services.arreter([nom], muet=True)
        if action != 'arreter':
            services.demarrer([nom], muet=True)
        return {'demarrer': 'démarre, prêt dans quelques secondes', 'arreter': 'arrêté', 'relancer': 'relancé, prêt dans quelques secondes'}[action]

    def o_installer(self, origine, etape):
        self._seule(origine)
        self.installation.lance(etape)
        return 'téléchargement lancé ; la fin sera annoncée'

    def o_historique(self, origine, quoi='conversation', chercher='', n=20):
        n, k = max(1, min(int(n), 60)), projets.plat(chercher).split()
        if quoi == 'actions':
            L = [(a['t'], f"{a['origine']} | {a['outil'].removeprefix('mcp__claudia__')} {a['resume'][:200]} | {a['decision']}{', échec' if a['ok'] == 0 else ''}") for a in self.activite(n=300)]
        else:
            L = [(e['t'], f"{'personne' if e['qui'] == 'toi' else 'toi'} : {e['texte'][:600]}") for e in self.base.lis('select * from echanges order by id desc limit 3000')]
        L = [(t, x) for t, x in L if all(m in projets.plat(x) for m in k)][:n]
        return '\n'.join(time.strftime('%d/%m %H:%M ', time.localtime(t)) + x for t, x in reversed(L)) or 'rien'

    def o_conversation_effacer(self, origine):
        self._seule(origine)
        self.oublie_conversation()
        return 'conversation effacée ; notes, rappels, tâches et mémoire restent'

    def o_noter(self, origine, texte='', id=None, fait=None, enlever=False):
        if id is None:
            if not texte.strip():
                raise ValueError('note vide')
            self.note_ajoute(texte)
            return 'noté'
        k = ({'texte': texte.strip()[:5000]} if texte.strip() else {}) | ({'fait': int(bool(fait))} if fait is not None else {})
        if not enlever and not k:
            raise ValueError('rien à changer')
        if not (self.base.enleve('notes', int(id)) if enlever else self.base.change('notes', int(id), **k)):
            raise ValueError(f'aucune note {id}')
        self.bus.dit('notes', L=self.notes())
        return 'supprimée' if enlever else 'changée'

    def o_notes(self, origine):
        return '\n'.join(f"{n['id']} {'[fait] ' if n['fait'] else ''}{n['texte']}" for n in self.notes()[:60]) or 'aucune note'

    def o_rappel(self, origine, texte='', dans_minutes=None, a=None, id=None, enlever=False):
        r = next((r for r in self.rappels.liste() if r['id'] == id), None)
        if id is not None and not r:
            raise ValueError(f'aucun rappel {id}')
        if enlever:
            if not r:
                raise ValueError('donne id')
            self.rappels.enleve(id)
            return 'supprimé'
        texte = texte.strip() or (r or {}).get('texte', '')
        if not texte:
            raise ValueError('donne un texte')
        if a:
            q = time.mktime(time.strptime(a[:16].replace('T', ' '), '%Y-%m-%d %H:%M'))
        elif dans_minutes:
            q = time.time() + 60 * float(dans_minutes)
        elif r:
            q = r['quand']
        else:
            raise ValueError('donne dans_minutes ou a')
        if q < time.time() - 60:
            raise ValueError('cette heure est passée')
        self.rappels.ajoute(q, texte)
        if r:
            self.rappels.enleve(id)
        return time.strftime('rappel posé le %d/%m à %H:%M', time.localtime(q))

    def o_rappels(self, origine):
        return '\n'.join(f"{r['id']} " + time.strftime('%d/%m %H:%M ', time.localtime(r['quand'])) + r['texte'] for r in self.rappels.liste()) or 'aucun rappel'

    def o_retenir(self, origine, fait='', oublier=''):
        if oublier:
            r = 'oublié : ' + consignes.oublie(oublier)
            self.bus.dit('memoire')
            return r
        if not fait.strip():
            raise ValueError('donne fait ou oublier')
        if re.search(r'(?:sk-|ghp_|github_pat_|xox[bp]-|AKIA)[\w-]{8,}|BEGIN [A-Z ]*PRIVATE KEY', fait):
            raise ValueError('cela ressemble à un secret : rien n\'est gardé')
        consignes.retiens(fait)
        self.bus.dit('memoire')
        return 'retenu'

    def o_ouvrir(self, origine, quoi):
        x = quoi.strip()
        if re.match(r'https?://', x):
            systeme.ouvre(x)
            return 'page ouverte'
        if projets.plat(x) in ('editeur', 'editor', 'projet', 'project'):
            return 'ouvert avec ' + self.ouvre_editeur(self._projet('', origine))
        p = Path(x).expanduser()
        a = self._projet_de(origine)
        p = p if p.is_absolute() or not a else a / p
        if p.is_dir():
            systeme.ouvre(str(p))
            return 'dossier ouvert'
        if p.is_file():  # jamais « execute » : l'editeur, pas le programme associe
            self.ouvre_editeur(a or p.parent, p)
            return 'fichier ouvert dans l\'éditeur'
        import difflib
        A, k = systeme.applications(), projets.plat(x)
        S = sorted(((1.0 if k in projets.plat(n).split() or k == projets.plat(n) else difflib.SequenceMatcher(None, k, projets.plat(n)).ratio(), n) for n in A), reverse=True)
        if not S or S[0][0] < .75:
            raise ValueError(f'rien trouvé pour « {x} »')
        systeme.lance_application(A[S[0][1]])
        return f'{S[0][1]} ouvert'

    def o_presse_papiers(self, origine, copier=None):
        if copier is None:
            return systeme.colle()[:20000] or 'presse-papiers vide'
        systeme.copie(copier)
        return 'copié'

    def o_voir_ecran(self, origine, vue=None, zone=None, depuis=None):
        if depuis:
            L = self.regard.passe(float(depuis))
            if not L:
                return "Aucun changement gardé en mémoire. Le réglage « Garder l'écran sous les yeux » doit être actif depuis assez longtemps."
            return [y for x in L for y in ({'type': 'text', 'text': f"il y a {x['il_y_a']} s :"}, {'type': 'image', 'data': x['b64'], 'mimeType': 'image/jpeg'})]
        t, b, x = self.regard.voit(config.lis('modele' if origine == 'conversation' else 'modele_taches'), vue, zone)
        return [{'type': 'image', 'data': b, 'mimeType': t}, {'type': 'text', 'text': x}]

    def o_annoter(self, origine, formes, vue=None, secondes=15, garder=False):
        return f"{self.regard.dessine(formes, vue, secondes, garder)} dessin(s) à l'écran"

    def o_effacer_dessins(self, origine):
        self.regard.efface()
        return 'effacé'

    def regarde(self, question):
        """L'ecran part avec la question quand elle en parle : Claude repond sans devoir le demander. (images, phrase), ou rien.
        Jamais si le bureau devait ouvrir une fenetre d'accord : c'est alors Claude qui demande a voir."""
        if not PARLE_ECRAN.search(projets.plat(question)) or not self.regard.sans_question():
            return (), ''
        try:
            t, b, x = self.regard.voit(config.lis('modele'))
            return ((t, b),), "\nÉCRAN (l'image jointe, prise à l'instant)\n" + x
        except (OSError, ValueError) as e:
            self.log(f'regard : {e}')
            return (), ''

    # --- extensions
    def extensions(self):
        return {**extensions.liste(), 'claude': extensions.chez_claude(), 'perso': sorted(claude.serveurs_perso()), 'catalogue': len(extensions.catalogue_brut())}

    def extensions_changees(self):
        "La session en cours finit sa reponse ; la suivante aura les extensions."
        self.bus.dit('extensions', _role='page')
        self.ligne.prepare()

    def _session(self):
        s = self.ligne.s
        if not s or not s.vivante() or not hasattr(s, 'controle'):
            raise OSError(tr("Claude n'est pas ouvert.", 'Claude is not running.'))
        return s

    def serveurs_etat(self):
        "Etat des serveurs MCP dans la conversation en cours, sans appeler Claude."
        if self.ligne.signature != self.ligne._signature() or not self.ligne.s:  # Claude se rouvre
            return {'pret': False, 'L': {}}
        r = self._session().controle('mcp_status')
        return {'pret': True, 'L': {s['name']: {'etat': s.get('status'), 'erreur': str(s.get('error') or '')[:300], 'outils': [o.get('name') for o in s.get('tools') or []][:200]} for s in r.get('mcpServers') or [] if s.get('name') != 'claudia'}}

    def serveur_connecte(self, nom):
        "Ouvre la page de connexion du service dans le navigateur. Le jeton reste gere par Claude Code."
        r = self._session().controle('mcp_authenticate', 40, serverName=nom)
        if r.get('authUrl'):
            if not re.match(r'https://|http://(?:localhost|127\.0\.0\.1)[:/]', r['authUrl']):
                raise ValueError(tr('Adresse de connexion refusée.', 'Sign-in address refused.'))
            systeme.ouvre(r['authUrl'])
        return {'ouvert': bool(r.get('authUrl'))}

    def extension_enleve(self, genre, nom):
        if genre == 'serveur':
            try:
                self._session().controle('mcp_clear_auth', 5, serverName=nom)  # oublie aussi la connexion au service
            except OSError:
                pass
        extensions.enleve(genre, nom)
        self.extensions_changees()

    def o_extensions(self, origine, chercher='', examiner=''):
        if examiner:
            r = extensions.examine(examiner)
            return ('à télécharger' if r['telecharge'] else 'sur ce PC') + '\n' + '\n'.join(f"{e['genre']} {e['nom']} | {extensions.taille(e['taille'])}, {e['fichiers']} fichier(s){' | déjà ajouté' if e['deja'] else ''}" for e in r['elements'][:80])
        if chercher:
            return '\n'.join(f"{e['cle']} | {e['desc'][:200]}" for e in extensions.catalogue(chercher)[:12]) or 'rien dans le catalogue ; un lien GitHub marche aussi'
        v = extensions.liste()
        L = [f"{g} {x['nom']} | {'active' if x['actif'] else 'en pause'}{' | ' + (x.get('desc') or '')[:160] if x.get('desc') else ''}{' | il manque ' + ', '.join(x['manque']) if x.get('manque') else ''}" for g, k in (('skill', 'skills'), ('plugin', 'plugins'), ('serveur', 'serveurs')) for x in v[k]]
        return '\n'.join(L) or 'aucune extension'

    def o_extension(self, origine, action, nom='', source='', elements=(), description='', contenu='', configuration=''):
        if origine != 'conversation':
            raise ValueError('une tâche de fond ne change pas les extensions')
        if action == 'ajouter':
            r = 'ajouté : ' + ', '.join(extensions.ajoute(source, elements))
        elif action == 'ecrire':
            r = 'skill écrite : ' + extensions.ecrit(nom, description, contenu)
        elif action == 'serveur':
            r = 'serveur ajouté : ' + ', '.join(extensions.ajoute_serveurs(configuration, nom))
        elif action in ('activer', 'desactiver', 'enlever'):
            x = extensions.trouve(nom)
            if not x:
                raise ValueError(f'extension « {nom} » introuvable')
            if action == 'enlever':
                self.extension_enleve(*x)
                return f'{x[1]} supprimé'
            extensions.active(*x, action == 'activer')
            r = f"{x[1]} {'activé' if action == 'activer' else 'en pause'}"
        else:
            raise ValueError('action inconnue')
        self.extensions_changees()
        return r + '. Disponible dès la prochaine question.'

    def o_montrer(self, origine, vue, precision=''):
        self.ouvre_dashboard(vue + (f'/{precision}' if re.fullmatch(r'[a-z0-9]{1,20}', str(precision)) else ''))
        return 'affiché'

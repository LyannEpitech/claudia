"""Ce que Claudia fait sans passer par Claude : immediat, gratuit, et possible hors ligne.

Seulement des phrases courtes et sans ambiguite ; tout le reste part a Claude."""
import re
import threading
import time

from pathlib import Path

from claudia import config, extensions, projets
from claudia.cerveau import modeles
from claudia.config import tr
from claudia.projets import plat

NOMBRES = {n: i for i, L in enumerate((('zero',), ('un', 'une', 'one', 'a', 'an'), ('deux', 'two'), ('trois', 'three'), ('quatre', 'four'), ('cinq', 'five'), ('six',), ('sept', 'seven'), ('huit', 'eight'), ('neuf', 'nine'), ('dix', 'ten'), ('onze', 'eleven'), ('douze', 'twelve'))) for n in L}
NOMBRES |= {'quinze': 15, 'fifteen': 15, 'vingt': 20, 'twenty': 20, 'vingt cinq': 25, 'trente': 30, 'thirty': 30, 'quarante': 40, 'forty': 40, 'quarante cinq': 45, 'cinquante': 50, 'fifty': 50, 'soixante': 60, 'sixty': 60}
_N = r'(\d+|' + '|'.join(sorted(NOMBRES, key=len, reverse=True)) + ')'
_U = r'(secondes?|seconds?|minutes?|min|heures?|hours?|h)'
DUREE = rf'(?:{_N} {_U}(?: (?:et )?(demie?|quart|{_N[1:-1]})(?: (?:minutes?))?)?|(half an hour|une demi heure))'
OUI = re.compile(r"(?:oui|ouais|ok|okay|d accord|vas y|go|c est bon|bien sur|tu peux|accorde|autorise|accepte|yes|yeah|yep|sure|go ahead|do it|allow|approve)(?: (?:oui|vas y|tu peux|c est bon|merci|claudia|please|do it|go ahead|sure))*")
NON = re.compile(r"(?:non|nan|no|nope|surtout pas|pas question|refuse|annule|arrete|laisse tomber|deny|don t|do not|cancel|stop)(?: .{0,30})?")
MODES = {'libre': 'libre', 'liberte': 'libre', 'free': 'libre', 'autonome': 'libre', 'demander': 'demander', 'demande': 'demander', 'permission': 'demander', 'ask': 'demander', 'lecture': 'lecture', 'lecture seule': 'lecture', 'read only': 'lecture'}
NIVEAUX = {'court': 'low', 'faible': 'low', 'bas': 'low', 'low': 'low', 'moyen': 'medium', 'medium': 'medium', 'long': 'high', 'eleve': 'high', 'haut': 'high', 'high': 'high',
           'tres long': 'xhigh', 'tres eleve': 'xhigh', 'tres haut': 'xhigh', 'extra': 'xhigh', 'xhigh': 'xhigh', 'x high': 'xhigh', 'extra high': 'xhigh', 'very high': 'xhigh', 'max': 'max', 'maximum': 'max', 'maximal': 'max'}
_EFFORT = '|'.join(sorted(NIVEAUX, key=len, reverse=True))
_POLI = re.compile(r'^(?:(?:est ce que )?tu peux |peux tu |s il te plait |alors |bon |euh |please |can you |could you )+|(?: s il te plait| stp| merci| please| thanks| maintenant| now)+$')


def nombre(x):
    return int(x) if x.isdigit() else NOMBRES[x]


def duree(t):
    "Secondes d'une duree dite (« dix minutes », « une heure et demie »), ou None. t est deja aplati."
    m = re.fullmatch(DUREE, t)
    if not m:
        return None
    if m[4]:
        return 1800
    u = m[2]
    f = 1 if u.startswith('s') else 60 if u.startswith('m') else 3600
    s = nombre(m[1]) * f
    if m[3]:
        s += f // 2 if m[3].startswith('demi') else f // 4 if m[3] == 'quart' else nombre(m[3]) * f // 60
    return s


def en_mots(s):
    s = round(s)
    h, m, r = s // 3600, s % 3600 // 60, s % 60
    L = [f'{n} {tr(a, b)}{"s" if n > 1 else ""}' for n, a, b in ((h, 'heure', 'hour'), (m, 'minute', 'minute'), (r, 'seconde', 'second')) if n]
    return tr(' et ', ' and ').join(L) or tr('0 seconde', '0 seconds')


def reponse(t):
    "Vrai, faux, ou None : la personne repond-elle a une demande de permission ?"
    p = plat(t)
    if OUI.fullmatch(p):
        return True
    if NON.fullmatch(p):
        return False


def reflexe(t, c):
    "Phrase a dire si la demande est deja traitee ; '' si elle l'est sans rien dire ; None si elle doit aller a Claude."
    p = _POLI.sub('', plat(t)).strip()
    if not p or len(p.split()) > 24:
        return None
    if re.fullmatch(r"(?:stop|arrete(?: toi| tout)?|tais toi|silence|chut|annule|laisse tomber|be quiet|shut up|cancel|never mind)", p):
        return tr("D'accord, j'arrête.", 'OK, stopping.') if c.arrete_tout() else ''
    if re.fullmatch(r"(?:arrete|cesse|stop)(?: de)? (?:m )?(?:ecouter|listening)|(?:coupe|mute|turn off|ferme)(?: le| ton| the| your)? (?:micro|mic|microphone)", p):
        config.change(eveil=False)
        c.reglages_changes()
        return tr("J'arrête d'écouter. Tu peux rouvrir le micro dans le dashboard.", 'I stopped listening. You can turn the microphone back on in the dashboard.')
    if re.fullmatch(r"(?:repete|redis le|tu peux repeter|repeat|say (?:it|that) again)", p):
        return c.dernier_dit or tr("Je n'ai encore rien dit.", 'I have not said anything yet.')
    if re.fullmatch(r"(?:quelle heure (?:est il|il est)|il est quelle heure|l heure|what time is it|what s the time)", p):
        return tr(time.strftime('Il est %-H heures %M.' if time.localtime().tm_min else 'Il est %-H heures.') if not _WIN else f'Il est {time.localtime().tm_hour} heures {time.localtime().tm_min:02d}.', time.strftime('It is %H:%M.'))

    # --- ecran
    if re.fullmatch(r"(?:efface|enleve|retire|supprime|cache|clear|remove|hide|erase)(?: (?:tout|all))?(?: (?:les|tes|ces|le|la|ton|ta|the|your))? (?:dessins?|fleches?|cercles?|cadres?|annotations?|traits?|drawings?|arrows?|circles?|boxes)(?: (?:de|a|on|from)(?: l| the)? (?:ecran|screen))?", p):
        c.regard.efface()
        return ''
    m = re.fullmatch(r"(?P<n>ne |arrete de |stop )?(?:garde un oeil sur|surveille|regarde|regarder|surveiller|watch|watching|keep an eye on) (?P<s>plus )?(?:l |mon |the |my )?(?:ecran|screen)(?P<p> en permanence| tout le temps| all the time)?", p)
    if m and (m['n'] or m['p'] or re.match('garde|surveille|keep', p)):
        config.change(regard=not m['n'])
        c.reglages_changes()
        threading.Thread(target=c.regle_regard, daemon=True).start()
        return tr('Je ne regarde plus ton écran.', 'I stopped watching your screen.') if m['n'] else tr("Je garde ton écran sous les yeux. Rien n'est enregistré sur le disque.", 'I am keeping an eye on your screen. Nothing is saved to disk.')

    # --- minuteurs et rappels
    m = re.fullmatch(rf"(?:(?:mets|lance|demarre|set|start)(?: moi)? )?(?:un |le |a )?(?:minuteur|timer|chrono)(?: (?:de|pour|dans|for|of))? (?P<d>{DUREE})", p)
    if m and (s := duree(m['d'])):
        c.rappels.ajoute(time.time() + s, tr(f'Ton minuteur de {en_mots(s)} est terminé.', f'Your {en_mots(s)} timer is done.'))
        return tr(f"C'est parti pour {en_mots(s)}.", f'{en_mots(s)}, starting now.')
    m = re.fullmatch(rf"(?:rappelle|rappel|remind)(?: moi| me)?(?: (?:dans|in)) (?P<d>{DUREE}) (?:de |d |que |qu |to |that )?(?P<q>.+)", p) or re.fullmatch(rf"(?:rappelle|remind)(?: moi| me)? (?:de |d |que |qu |to |that )?(?P<q>.+) (?:dans|in) (?P<d>{DUREE})", p)
    if m and (s := duree(m['d'])):
        c.rappels.ajoute(time.time() + s, original(t, m['q']))
        return tr(f'Je te le rappelle dans {en_mots(s)}.', f'I will remind you in {en_mots(s)}.')

    # --- notes
    m = re.match(r"\W*(?:(?:prends|fais|ajoute)(?: moi)?(?: une)? note|note|take a note)(?! bien\b)(?: que| de| that)?\s*[:,]?\s+(\S.{2,})$", t, re.I | re.S)
    if m:
        c.note_ajoute(m[1].strip())
        return tr("C'est noté.", 'Noted.')

    # --- modele et effort
    m = re.fullmatch(r"(?:passe|bascule|mets toi|change|utilise|prends|switch|use|go)(?: (?:sur|a|en|avec|vers|pour|to|with))?(?: le| the)?(?: modele| model)? (?P<n>(?:opus|sonnet|haiku|fable)(?: [a-z0-9]+){0,3}?)(?P<f> (?:pour|for) (?:les |the )?(?:background )?(?:taches|tasks)(?: de fond)?)?", p)
    if m:
        x = modeles.trouve(m['n'])
        if not x:
            return tr(f"Je n'ai pas trouvé {original(t, m['n'])} dans tes modèles.", f"I could not find {original(t, m['n'])} among your models.") if re.fullmatch(r'\w+(?: \d+)*', m['n']) else None
        config.change(**{'modele_taches' if m['f'] else 'modele': x['valeur']})
        c.reglages_changes()
        return tr(f"Je passe sur {x['nom']}", f"Switching to {x['nom']}") + (tr(' pour les tâches de fond.', ' for background tasks.') if m['f'] else '.')
    m = re.fullmatch(rf"(?:(?:passe|mets|regle|monte|baisse|set|switch|go)(?: en| to)? )?(?:l |le |the )?(?:(?:niveau d |mode )?effort|temps de reflexion)(?: level)?(?: a| au| en| sur| to)? (?P<n>{_EFFORT})|(?:(?:set|switch to|go to|use) )?(?P<e>{_EFFORT}) effort", p)
    if m:
        config.change(effort=NIVEAUX[m['n'] or m['e']])
        c.reglages_changes()
        return effort_en_clair()
    if re.fullmatch(r"(?:quel modele(?: claude)?(?: (?:tu utilises|utilises tu|es tu|tu es))?|(?:tu utilises|tu es) quel modele|(?:which|what) model(?: are you(?: using)?| do you use)?)", p):
        x = modeles.fiche_de(config.lis('modele'))
        return tr("J'utilise ", 'I use ') + (x['nom'] if x else config.lis('modele')) + '. ' + effort_en_clair()

    # --- projets
    if re.fullmatch(r"(?:quel (?:est le )?projet(?: (?:actif|en cours))?|(?:sur )?quel projet(?: on est| es tu| sommes nous)?|which project(?: is (?:this|active))?|what project(?: is active)?)", p):
        a = projets.actif()
        return tr(f'On est sur {a.name}.', f'We are on {a.name}.') if a else tr('Aucun projet ouvert.', 'No open project.')
    m = re.fullmatch(r"(?:ouvre|passe (?:sur|a|au)|va (?:sur|dans)|change (?:de projet )?(?:pour|vers)|bascule (?:sur|vers)|open|switch to|go to)(?: le| the)? (?:projet |project )?(?P<n>.+?)(?: project)?", p)
    if m and ('projet' in p or 'project' in p or not re.match(r'ouvre|open|va |go ', p)):
        x = projets.trouve(m['n'])
        if x:
            c.projet(x)
            return projets.en_clair(x)
        if 'projet' in p or 'project' in p:
            return tr(f"Je ne trouve pas de projet « {m['n']} ».", f"I cannot find a project called {m['n']}.")
    a = projets.actif()
    if a:
        if re.fullmatch(r"(?:(?:donne|dis)(?: moi)? )?(?:l )?(?:etat (?:du projet|git|du depot)|status(?: git)?|git status|(?:project|repo) status|ou (?:en )?est le projet)", p):
            return projets.en_clair(a)
        m = re.fullmatch(r"(?:re)?(?:lance|fais tourner|execute|run|demarre|start)(?: moi)? (?:les |le |la |the )?(?P<n>tests?|build|construction|serveur|server|dev|lint)(?: du projet)?", p)
        if m:
            n = {'construction': 'construire'}.get(m['n'], m['n'])
            if not projets.commande(a, n):
                return None  # Claude saura peut-etre comment faire
            e = c.executions.lance(a, n, voix=True)
            return tr(f'Je lance {e.nom} sur {a.name}.', f'Running {e.nom} on {a.name}.')
        if re.fullmatch(r"(?:arrete|coupe|stoppe|stop)(?: le| the)? (?:serveur|server|dev|tests|build)", p):
            L = [e for e in c.executions.en_cours() if e.projet == a]
            for e in L:
                c.executions.arrete(e.id)
            return tr("C'est arrêté.", 'Stopped.') if L else tr('Rien ne tourne sur ce projet.', 'Nothing is running on this project.')

    # --- taches de fond
    if re.fullmatch(r"(?:arrete|annule|stoppe|stop|cancel)(?: la| ta| the| your)? (?:tache(?: de fond)?|background task|task)", p) and len(c.taches.L) == 1:
        c.taches.arrete(next(iter(c.taches.L)))
        return tr("J'arrête la tâche. Les fichiers déjà modifiés restent, et tu peux la reprendre plus tard.", 'Stopping the task. Files already changed stay as they are, and you can resume it later.')
    if re.fullmatch(r"(?:reprends?|reprendre|continue|resume)(?: la| ta| the| your)? (?:derniere |last )?(?:tache(?: de fond)?|background task|task)(?: coupee| arretee| interrompue)?", p):
        x = c.taches.reprenable()
        if x:
            try:
                c.taches.reprend(x['id'])
            except ValueError as e:
                return str(e)
            return tr(f"Je reprends la tâche sur {Path(x['projet']).name}.", f"Resuming the task on {Path(x['projet']).name}.")
    if re.fullmatch(r"(?:ouvr(?:e|ir)|affiche|montre|open|show)(?: moi| me)?(?: l| la| ton| the| your)? (?:aide|documentation|doc|manuel|help|manual)", p):
        c.ouvre_dashboard('aide')
        return ''
    if re.fullmatch(r"(?:ouvr(?:e|ir)|affiche|montre|relance|lance|open|show|start)(?: moi| me)?(?: l| la| the)? (?:assistant(?: d)? installation|installation|setup(?: assistant)?)", p):
        c.ouvre_dashboard('depart')
        return ''

    # --- extensions
    if re.fullmatch(r"(?:(?:quelles?|liste|montre|donne|what|which|list|show)(?: moi| me)?(?: sont| are)? )?(?:tes|les|your|the)? ?(?:skills?|plugins?|extensions?|competences|serveurs mcp|mcp(?: servers?)?)(?: (?:as tu|tu as|do you have|installes?|installees|installed))?", p) and len(p.split()) > 1:
        v = extensions.liste()
        L = [x['nom'].replace('-', ' ') for k in ('skills', 'plugins', 'serveurs') for x in v[k] if x['actif'] and not x.get('plugin')]
        c.ouvre_dashboard('extensions')
        return tr(f"J'ai {len(L)} extension{'s' if len(L) > 1 else ''} : ", f"I have {len(L)} extension{'s' if len(L) > 1 else ''}: ") + ', '.join(L[:8]) + (tr(', et d\'autres.', ', and more.') if len(L) > 8 else '.') if L else tr("Je n'ai aucune extension active. Tu peux en ajouter dans le dashboard.", 'I have no active extension. You can add some in the dashboard.')
    m = re.fullmatch(r"(?P<a>re ?active|active|allume|enable|turn on|desactive|eteins|mets en pause|disable|turn off|pause)(?: moi)?(?: (?:la|le|l|the))? (?P<g>skill|competence|plugin|extension|serveur(?: mcp)?|server|mcp)(?: mcp)? (?P<n>.+)", p)
    if m:
        x = extensions.trouve(m['n'], {'skill': 'skill', 'competence': 'skill', 'plugin': 'plugin', 'extension': ''}.get(m['g'], 'serveur'))
        if not x:
            return tr(f"Je ne trouve pas d'extension « {original(t, m['n'])} ».", f"I cannot find an extension called {original(t, m['n'])}.")
        oui = not re.match('desactive|eteins|mets|disable|turn off|pause', m['a'])
        extensions.active(*x, oui)
        c.extensions_changees()
        d = x[1].replace('-', ' ')
        return tr(f'{d} est activé.', f'{d} is on.') if oui else tr(f'{d} est en pause.', f'{d} is paused.')

    # --- Claudia elle-meme
    m = re.fullmatch(r"(?:(?:passe|mets toi|switch|go)(?: en| to| in| into)? )?mode (?P<m>[a-z ]+?)|(?:switch to |go to )?(?P<e>free|ask|read only) mode", p)
    if m and (x := MODES.get(m['m'] or m['e'])):
        config.change(permission=x)
        c.reglages_changes()
        return {'libre': tr("Mode libre : j'agis sans demander" + (", sauf pour l'irréversible." if config.lis('garde') else '.'), 'Free mode: I act without asking' + (', except when it cannot be undone.' if config.lis('garde') else '.')),
                'demander': tr('Je te demanderai avant chaque modification.', 'I will ask before every change.'),
                'lecture': tr('Lecture seule : je ne change plus rien.', 'Read only: I no longer change anything.')}[x]
    if re.fullmatch(r"(?:ouvr(?:e|ir)|affiche|montre|open|show)(?: moi| me)?(?: le| ton| the| your)? (?:dashboard|tableau de bord|interface)", p):
        c.ouvre_dashboard()
        return ''
    return None


def effort_en_clair():
    x = modeles.effort(config.lis('modele'), config.lis('effort'))
    return {None: tr("Ce modèle n'a pas de niveau d'effort.", 'This model has no effort level.'), 'low': tr('Effort court.', 'Low effort.'), 'medium': tr('Effort moyen.', 'Medium effort.'), 'high': tr('Effort long.', 'High effort.'),
            'xhigh': tr('Effort très long.', 'Extra high effort.'), 'max': tr('Effort maximal : mes réponses seront bien plus lentes.', 'Maximum effort: my answers will be much slower.')}[x]


def original(t, plate):
    "Retrouve dans la phrase d'origine le morceau aplati, avec ses accents."
    mots = t.split()
    n = len(plate.split())
    for i in range(len(mots)):
        for j in range(len(mots), i, -1):
            if plat(' '.join(mots[i:j])) == plate:
                return ' '.join(mots[i:j]).strip(' .,;:!?')
            if len(mots[i:j]) < n // 2:
                break
    # un article colle (« d'appeler ») : le plus court morceau qui le contient
    for n in range(1, len(mots) + 1):
        for i in range(len(mots) - n, -1, -1):
            if plat(' '.join(mots[i:i + n])).endswith(plate):
                return re.sub(r"^\w{1,2}['’]", '', ' '.join(mots[i:i + n])).strip(' .,;:!?')
    return plate


from claudia.systeme import WINDOWS as _WIN  # noqa: E402

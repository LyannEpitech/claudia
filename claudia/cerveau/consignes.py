"""Ce que Claude sait d'avance : son role, la memoire, les consignes du projet, et la situation a chaque message."""
import time
from pathlib import Path

from claudia import config, projets

MEMOIRE = config.chemin('memoire.md')
MAX = 16000
TACHE = """
# Cette session
Tu travailles en arrière-plan sur une tâche confiée par la personne. Elle ne suit pas en direct et ne peut pas répondre à une question : prends les choix raisonnables et signale-les.
Mène la tâche au bout et vérifie-la (tests, exécution). Ta toute dernière réponse sera le compte rendu : une phrase à dire à voix haute, puis `### Compte rendu` et les points utiles."""


def _lit(p):
    try:
        return Path(p).read_text(encoding='utf8').strip()[:MAX]
    except (OSError, UnicodeDecodeError):
        return ''


def memoire():
    return _lit(MEMOIRE)


def garde_memoire(x):
    f = Path(MEMOIRE + '.tmp')
    f.write_text(x[:MAX].rstrip() + '\n', encoding='utf8')
    f.replace(MEMOIRE)


def retiens(x):
    garde_memoire((memoire() + '\n- ' + ' '.join(x.split())[:500]).strip())


def oublie(x):
    "Retire de la memoire la ligne qui parle de x. Renvoie la ligne retiree."
    k, L = projets.plat(x), memoire().split('\n')
    V = [l for l in L if k and k in projets.plat(l)]
    if len(V) != 1:
        raise ValueError('plusieurs lignes correspondent, sois plus précis : ' + ' ; '.join(V[:6]) if V else 'rien de tel en mémoire')
    garde_memoire('\n'.join(l for l in L if l != V[0]))
    return V[0].lstrip('- ')


def consignes(dossier=None, tache=False):
    x = Path(__file__).with_name('consignes.md').read_text(encoding='utf8').replace('{langue}', config.tr('français', 'anglais (English)'))
    if tache:
        x += TACHE
    if config.lis('permission') == 'lecture':
        x += "\n\n# Mode lecture seule\nLa personne ne veut aucune modification. Lis, explique, propose, lance les tests avec `lancer`, mais ne change rien."
    m = memoire()
    if m:
        x += '\n\n# Ce que tu as retenu de la personne\n' + m
    if dossier:
        for n in ('CLAUDE.md', 'AGENTS.md'):
            c = _lit(Path(dossier) / n)
            if c:
                x += f'\n\n# Consignes du projet ({n})\n{c}'
                break
    return x


def en_clair(L):
    return '\n'.join(f"{time.strftime('%H:%M', time.localtime(e['t']))} {'Personne' if e['qui'] == 'toi' else 'Toi'} : {e['texte'][:500]}" for e in L)


def situation(projet, executions=(), taches=()):
    L = [time.strftime('DATE %A %d/%m/%Y %H:%M')]
    if projet:
        g = projets.git(projet)
        L.append(f'PROJET {projet.name}' + (f" ; branche {g['branche']}, {g['modifies']} fichier(s) modifié(s), {g['avance']} commit(s) à pousser" if g and not g.get('erreur') else ' ; sans Git'))
    else:
        L.append('PROJET aucun (conversation générale)')
    L += [f"SITUATION « {e.nom} » {'tourne' if e.fin is None else e.verdict}{' sur ' + e.adresse if e.adresse else ''} [exécution {e.id}]" for e in executions][-3:]
    L += [f"SITUATION tâche de fond {t['id']} ({t['etat']}) : {t['consigne'][:80]}" for t in taches][-3:]
    return '\n'.join(L)

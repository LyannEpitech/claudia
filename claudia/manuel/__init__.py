"""La documentation de Claudia. La page Aide l'affiche, et Claudia la lit avant de repondre sur elle-meme.

Un fichier par langue. « # cle | Titre » ouvre un chapitre, « ## Titre » une partie. {reglages} est rempli d'apres le code : il ne peut pas mentir."""
import re
from pathlib import Path

from claudia import config
from claudia.projets import plat

VIDES = set('le la les l un une des du de d a au aux et ou en est ce que qui quoi comment pourquoi je tu il elle on mon ma mes ton ta tes pour sur dans avec ne pas plus se s c the of to is are how what why do does i you my your in on for with it and or can'.split())


def _reglages():
    return '\n'.join(f'`{n}` | {config.tr(*config.SENS[n])} {config.tr("Valeurs", "Values")} : {config.admis(n)}.' for n in config.CHOIX)


def chapitres():
    x = Path(__file__).with_name(config.tr('fr', 'en') + '.md').read_text(encoding='utf8').replace('{reglages}', _reglages())
    return [{'cle': c, 'titre': t.strip(), 'texte': y.strip()} for c, t, y in re.findall(r'^# (\w+) \| (.+)\n([\s\S]*?)(?=^# \w+ \||\Z)', x, re.M)]


def parties():
    "[(chapitre, titre, texte)]"
    L = []
    for c in chapitres():
        for i, m in enumerate(re.split(r'^## ', c['texte'], flags=re.M)):
            t, _, y = m.partition('\n') if i else (c['titre'], '', m)
            if y.strip():
                L.append((c['cle'], t.strip(), y.strip()))
    return L


def cherche(mots, n=4):
    "Les parties qui parlent le mieux de ces mots."
    K = [k for k in plat(mots).split() if k not in VIDES] or plat(mots).split()
    P, S = parties(), []
    racine = lambda k: k[:max(4, len(k) - 2)]  # « permissions » trouve « permission »
    rares = {k: 1 / (1 + sum(racine(k) in plat(t + ' ' + y) for _, t, y in P)) for k in K}
    for c, t, y in P:
        a, b = plat(c + ' ' + t), plat(y)
        s = sum(rares[k] * (4 * (racine(k) in a) + min(3, b.count(racine(k)))) for k in K)
        if s:
            S.append((s, c, t, y))
    return [x[1:] for x in sorted(S, key=lambda x: -x[0])[:n]]


def repond(sujet=''):
    C = chapitres()
    c = next((c for c in C if plat(sujet) in (c['cle'], plat(c['titre']))), None) if sujet else None
    if c:
        return f"# {c['titre']}\n{c['texte']}"
    if sujet and (L := cherche(sujet)):
        return '\n\n'.join(f'## {t} (chapitre {c})\n{y}' for c, t, y in L)
    return ('rien sur ce sujet. ' if sujet else '') + 'Chapitres :\n' + '\n'.join(f"{c['cle']} | {c['titre']}" for c in C)

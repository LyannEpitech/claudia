"""Commandes d'un projet (tests, construction, serveur) lancees par Claudia, avec leur sortie en direct et un verdict court."""
import collections
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from claudia import projets, systeme
from claudia.config import tr

LIGNES = 3000
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)')
ADRESSE = re.compile(r'https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?[^\s"\'<>)]*')
# (motif de fin, reussis, rates) : la derniere ligne qui correspond l'emporte
BILANS = (
    re.compile(r'(?=.*\b(?:passed|failed|error)).*\bin [\d.]+ ?s'),                 # pytest
    re.compile(r'^\s*Tests:?\s+.*\b(?:passed|failed)\b'),                           # jest, vitest
    re.compile(r'^test result: '),                                                  # cargo
)


def environnement():
    "Celui de la personne, sans ce qui vient d'une session Claude."
    return {**{k: v for k, v in os.environ.items() if not k.upper().startswith(('ANTHROPIC_', 'CLAUDE_', 'CLAUDECODE', 'CLAUDIA_'))}, 'NO_COLOR': '1', 'PYTHONUNBUFFERED': '1', 'PYTHONIOENCODING': 'utf-8'}


def compte(lignes):
    "(reussis, rates) d'apres la sortie d'un outil de test, ou None."
    lignes = list(lignes)
    for l in reversed(lignes[-200:]):
        if any(b.search(l) for b in BILANS):
            n = lambda m: sum(int(x) for x in re.findall(r'(\d+) ' + m, l))
            return n('passed'), n('failed') + n('errors?')
    texte = '\n'.join(lignes[-60:])
    m = re.search(r'^Ran (\d+) tests? in', texte, re.M)  # unittest
    if m:
        r = sum(int(x) for x in re.findall(r'(?:failures|errors)=(\d+)', texte))
        return int(m[1]) - r, r
    if (ok := len(re.findall(r'^ok\s+\S+', texte, re.M))) + (ko := len(re.findall(r'^FAIL\s+\S+', texte, re.M))):  # go
        return ok, ko
    return None


class Execution:
    def __init__(self, id_, projet, nom, commande):
        self.id, self.projet, self.nom, self.commande = id_, projet, nom, commande
        self.t, self.fin, self.code, self.verdict, self.adresse = time.time(), None, None, None, None
        self.lignes, self.total, self.arret = collections.deque(maxlen=LIGNES), 0, False

    def fiche(self):
        return {'id': self.id, 'projet': self.projet.name, 'chemin': str(self.projet), 'nom': self.nom, 'commande': self.commande if isinstance(self.commande, str) else ' '.join(self.commande),
                't': self.t, 'fin': self.fin, 'code': self.code, 'verdict': self.verdict, 'adresse': self.adresse}


class Executions:
    def __init__(self, base, bus, dit=lambda x: None):
        self.base, self.bus, self.dit, self.L, self.verrou = base, bus, dit, {}, threading.RLock()

    def lance(self, projet, nom, voix=False):
        "Lance une commande connue du projet. voix : le resultat sera dit."
        c = projets.commande(projet, nom)
        if not c:
            raise ValueError(tr(f"{projet.name} n'a pas de commande « {nom} ».", f'{projet.name} has no "{nom}" command.'))
        with self.verrou:
            e = next((e for e in self.L.values() if e.fin is None and e.projet == projet and e.nom == c['nom']), None)
            if e:
                return e
            x = c['commande']
            texte = x if isinstance(x, str) else ' '.join(x)
            e = Execution(self.base.ajoute('executions', t=time.time(), projet=str(projet), nom=c['nom'], commande=texte), projet, c['nom'], x)
            e.genre = c['genre']
            coquille = isinstance(x, str) or systeme.WINDOWS
            try:
                e.p = subprocess.Popen(subprocess.list2cmdline(x) if coquille and not isinstance(x, str) else x, shell=coquille, cwd=projet, env=environnement(), stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=systeme.SANS_FENETRE, **({} if systeme.WINDOWS else {'start_new_session': True}))
            except OSError as x:
                self.base.change('executions', e.id, fin=time.time(), code=127, verdict=str(x)[:200])
                raise ValueError(tr(f'Je ne peux pas lancer {texte} : programme introuvable.', f'Cannot run {texte}: program not found.')) from None
            self.L[e.id] = e
        self.bus.dit('execution', **e.fiche())
        threading.Thread(target=self._suit, args=(e, voix), daemon=True).start()
        return e

    def _suit(self, e, voix):
        lot = []
        verrou = threading.Lock()

        def pousse():
            nonlocal lot
            with verrou:
                L, lot = lot, []
                if L:  # sous le verrou : les paquets partent dans l'ordre, avec leur vrai numero
                    self.bus.dit('sortie', _role='page', id=e.id, de=e.total - len(L), lignes=L)

        def battement():  # les lignes partent par paquets : une sortie bavarde ne noie pas la page
            while e.fin is None:
                time.sleep(.12)
                pousse()

        threading.Thread(target=battement, daemon=True).start()
        for b in e.p.stdout:
            l = ANSI.sub('', b.decode('utf8', 'replace').rstrip('\r\n').split('\r')[-1])[:2000]
            with verrou:
                e.lignes.append(l)
                e.total += 1
                lot.append(l)
            if not e.adresse and (m := ADRESSE.search(l)):
                e.adresse = m[0].rstrip('.,/')
                self.bus.dit('execution', **e.fiche())
        e.code = e.p.wait()
        e.p.stdout.close()
        e.verdict = self._verdict(e)
        e.fin = time.time()
        pousse()
        self.base.change('executions', e.id, fin=e.fin, code=e.code, verdict=e.verdict, sortie='\n'.join(list(e.lignes)[-400:]))
        self.bus.dit('execution', **e.fiche())
        if voix and not e.arret:
            self.dit(e.verdict)
        with self.verrou:
            for i in sorted(i for i, x in self.L.items() if x.fin)[:-20]:
                del self.L[i]

    def _verdict(self, e):
        if e.arret:
            return tr(f'{e.nom} : arrêté.', f'{e.nom}: stopped.')
        n = compte(e.lignes) if e.genre == 'tests' else None
        if n and n[1]:
            return tr(f"{e.projet.name} : {n[1]} test{'s' if n[1] > 1 else ''} en échec sur {sum(n)}.", f"{e.projet.name}: {n[1]} of {sum(n)} tests failed.")
        if n and e.code == 0:
            return tr(f"{e.projet.name} : {n[0]} test{'s' if n[0] > 1 else ''} réussi{'s' if n[0] > 1 else ''}.", f"{e.projet.name}: {n[0]} test{'s' if n[0] > 1 else ''} passed.")
        if e.code == 0:
            return tr(f'{e.nom} sur {e.projet.name} : terminé sans erreur.', f'{e.nom} on {e.projet.name}: finished without errors.')
        return tr(f'{e.nom} sur {e.projet.name} : échec, code {e.code}.', f'{e.nom} on {e.projet.name}: failed, code {e.code}.')

    def arrete(self, id_):
        e = self.L.get(id_)
        if e and e.fin is None:
            e.arret = True
            systeme.tue(e.p.pid)
        return bool(e)

    def en_cours(self):
        return [e for e in self.L.values() if e.fin is None]

    def derniere(self, projet=None):
        L = [e for e in self.L.values() if projet is None or e.projet == projet]
        return max(L, key=lambda e: e.t) if L else None

    def sortie(self, id_, n=LIGNES):
        e = self.L.get(id_)
        if e:
            L = list(e.lignes)[-n:]
            return {**e.fiche(), 'de': e.total - len(L), 'lignes': L}
        r = self.base.lis('select * from executions where id=?', id_)
        if not r:
            raise ValueError('execution inconnue')
        r = r[0]
        return {**r, 'projet': Path(r['projet']).name, 'chemin': r['projet'], 'adresse': None, 'de': 0, 'lignes': (r.pop('sortie') or '').split('\n')}

    def ferme(self):
        for e in self.en_cours():
            self.arrete(e.id)

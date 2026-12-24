"""Base SQLite : conversation, notes, rappels, taches, executions et journal d'activite."""
import json
import sqlite3
import threading
import time

from claudia import config

SCHEMA = '''
create table if not exists echanges(id integer primary key, t real, qui text, texte text, projet text, fiche text);
create table if not exists notes(id integer primary key, t real, texte text, fait integer default 0, projet text);
create table if not exists rappels(id integer primary key, quand real, texte text, fait integer default 0);
create table if not exists taches(id integer primary key, t real, fin real, projet text, consigne text, etat text, resultat text);
create table if not exists executions(id integer primary key, t real, fin real, projet text, nom text, commande text, code integer, verdict text, sortie text);
create table if not exists activite(id integer primary key, t real, origine text, projet text, outil text, resume text, detail text, decision text, ok integer);
create table if not exists accords(id integer primary key, tache integer, t real, outil text, entree text, reponse integer, raison text, annule integer default 0);
create index if not exists activite_o on activite(origine, id);
create index if not exists activite_t on activite(t);
create index if not exists echanges_t on echanges(t);
create index if not exists rappels_q on rappels(fait, quand);
'''
JSONS = ('fiche', 'detail', 'entree')
# colonnes venues apres la premiere version
AJOUTS = {'taches': {'session': 'text', 'pid': 'integer', 'etape': 'text', 'dit': 'text', 'modele': 'text', 'effort': 'text', 'depart': 'real', 'avant': 'real', 'reprise': 'text', 'stop': 'integer default 0', 'dite': 'integer default 1'}}


class Base:
    def __init__(self, fichier=None, coeur=True):
        "coeur : faux pour un programme de tache, qui partage la base du coeur."
        self.verrou, self.fichier = threading.RLock(), str(fichier or config.chemin('claudia.db'))
        self.c = sqlite3.connect(self.fichier, check_same_thread=False, timeout=20)
        self.c.row_factory = sqlite3.Row
        self.c.execute('pragma journal_mode=wal')
        self.c.execute('pragma synchronous=normal')
        self.c.executescript(SCHEMA)
        for table, C in AJOUTS.items():
            la = {x[1] for x in self.c.execute(f'pragma table_info({table})')}
            for n, genre in C.items():
                if n not in la:
                    try:
                        self.c.execute(f'alter table {table} add column {n} {genre}')
                    except sqlite3.OperationalError:
                        pass  # ajoutee au meme instant par un autre programme
        if coeur:  # une commande lancee par le coeur s'est arretee avec lui ; une tache, non (voir taches.py)
            self.c.execute("update executions set code=-1, fin=?, verdict='interrompue' where fin is null", (time.time(),))
        self.c.commit()

    def ajoute(self, table, **k):
        k = {n: json.dumps(v, ensure_ascii=False) if n in JSONS and v is not None else v for n, v in k.items()}
        with self.verrou:
            r = self.c.execute(f"insert into {table}({','.join(k)}) values({','.join('?' * len(k))})", tuple(k.values()))
            self.c.commit()
            return r.lastrowid

    def change(self, table, id_, **k):
        with self.verrou:
            r = self.c.execute(f"update {table} set {','.join(n + '=?' for n in k)} where id=?", (*k.values(), id_))
            self.c.commit()
            return r.rowcount

    def execute(self, requete, *a):
        with self.verrou:
            r = self.c.execute(requete, a)
            self.c.commit()
            return r.rowcount

    def enleve(self, table, id_):
        with self.verrou:
            r = self.c.execute(f'delete from {table} where id=?', (id_,))
            self.c.commit()
            return r.rowcount

    def lis(self, requete, *a):
        with self.verrou:
            L = [dict(x) for x in self.c.execute(requete, a)]
        for d in L:
            for n in JSONS:
                if d.get(n):
                    d[n] = json.loads(d[n])
        return L

    def nettoie(self, jours=60):
        "Oublie les vieilles traces ; notes et rappels restent."
        t = time.time() - 86400 * jours
        with self.verrou:
            for x in ('echanges', 'activite', 'executions', 'taches', 'accords'):
                self.c.execute(f'delete from {x} where t<?' + (' and fin is not null' if x == 'taches' else ''), (t,))
            self.c.execute('delete from rappels where fait=1 and quand<?', (t,))
            self.c.commit()

    def ferme(self):
        with self.verrou:
            self.c.close()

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
create index if not exists activite_t on activite(t);
create index if not exists echanges_t on echanges(t);
create index if not exists rappels_q on rappels(fait, quand);
'''
JSONS = ('fiche', 'detail')


class Base:
    def __init__(self, fichier=None):
        self.verrou = threading.RLock()
        self.c = sqlite3.connect(fichier or config.chemin('claudia.db'), check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        self.c.execute('pragma journal_mode=wal')
        self.c.execute('pragma synchronous=normal')
        self.c.executescript(SCHEMA)
        # ce qui tournait quand Claudia s'est arretee ne tourne plus
        self.c.execute("update taches set etat='interrompue', fin=? where fin is null", (time.time(),))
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
            for x in ('echanges', 'activite', 'executions', 'taches'):
                self.c.execute(f'delete from {x} where t<?', (t,))
            self.c.execute('delete from rappels where fait=1 and quand<?', (t,))
            self.c.commit()

    def ferme(self):
        with self.verrou:
            self.c.close()

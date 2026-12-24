"""Serveur local (127.0.0.1) : dashboard, evenements en direct, et portes du service vocal et des outils.

Protection : une cle tiree au hasard, gardee dans donnees/app.json (lisible par la personne seule), ouvre la page une fois puis devient un temoin
illisible par les scripts. Toute demande venue d'un autre site, d'un autre nom d'hote ou sans la cle est refusee."""
import gzip
import hashlib
import hmac
import json
import mimetypes
import os
import queue
import re
import secrets
import signal
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from claudia import config, extensions, manuel, projets, systeme
from claudia.cerveau import consignes, modeles
from claudia.config import tr

PAGE = Path(__file__).with_name('page')
INFOS = config.chemin('app.json')
POLITIQUE = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; manifest-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'")
CORPS_MAX, IMAGE_MAX = 300_000, 16_000_000
IMAGES = ('image/png', 'image/jpeg', 'image/webp', 'image/gif')


def _connu(x):
    "Seuls les projets que Claudia connait : une page ne peut pas designer n'importe quel dossier."
    p = next((p for p in projets.liste() if str(p) == x), None)
    if not p:
        raise ValueError(tr('Projet inconnu.', 'Unknown project.'))
    return p


def _images(L):
    R = []
    for i in (L or [])[:4]:
        if i['type'] not in IMAGES or not re.fullmatch(r'[A-Za-z0-9+/=]+', i['b64']):
            raise ValueError('image')
        R.append((i['type'], i['b64']))
    return R


def _page():
    "Version des fichiers du dashboard : une page restee ouverte pendant une mise a jour se recharge."
    return hashlib.sha256(b''.join(p.name.encode() + p.read_bytes() for p in sorted(PAGE.iterdir()) if p.is_file())).hexdigest()[:16]


def _reglages(c, d):
    if 'projet' in d:
        raise ValueError('projet')
    return c.regle(**d)


def _ferme_regard(c):
    config.change(regard=False)
    c.reglages_changes()
    c.regard.ferme()


def _projet(c, d):
    c.projet(_connu(d['chemin']) if d.get('chemin') else None)


def _question(c, d):
    c.entend(str(d.get('texte', '')), 'ECRIT', _images(d.get('images')))


def _note(c, d):
    if d.get('id'):
        if d.get('enleve'):
            c.base.enleve('notes', int(d['id']))
        else:
            c.base.change('notes', int(d['id']), **{k: (int(bool(d[k])) if k == 'fait' else str(d[k])[:5000]) for k in ('fait', 'texte') if k in d})
        c.bus.dit('notes', L=c.notes())
    elif str(d.get('texte', '')).strip():
        c.note_ajoute(str(d['texte']).strip())


def _rappel(c, d):
    if d.get('enleve'):
        c.rappels.enleve(int(d['id']))
    else:
        import time
        if not str(d['texte']).strip() or float(d['quand']) < time.time() - 60:
            raise ValueError(tr('Il faut un texte et une heure à venir.', 'A text and a future time are needed.'))
        c.rappels.ajoute(float(d['quand']), str(d['texte']))


def _service(c, d):
    from claudia import services
    if d['nom'] not in ('voix', 'bulle') or d['action'] not in ('demarrer', 'arreter'):
        raise ValueError('service')
    getattr(services, d['action'])([d['nom']], muet=True)


def _parler(c, d):
    if not c.bus.presents('voix'):
        raise ValueError(tr("Le service vocal n'est pas lancé.", 'The voice service is not running.'))
    c.bus.dit('parler', _role='voix', actif=bool(d.get('actif', True)), bascule=bool(d.get('bascule')))


def _memoire(c, d):
    consignes.garde_memoire(str(d['texte']))
    c.ligne.prepare()


def _extension(c, d):
    "Toutes les actions de la page Extensions."
    a, genre, nom = d['action'], str(d.get('genre', '')), str(d.get('nom', ''))
    r = {}
    if a == 'examiner':
        return extensions.examine(d['source'])
    if a == 'connecter':
        return c.serveur_connecte(nom)
    if a == 'enlever':
        return c.extension_enleve(genre, nom)
    if a == 'ajouter':
        r = {'noms': extensions.ajoute(d['source'], [str(x) for x in d.get('elements') or []])}
    elif a == 'ecrire':
        r = {'noms': [extensions.ecrit(nom, str(d.get('description', '')), str(d.get('contenu', '')), d.get('texte'))]}
    elif a == 'serveur':
        r = {'noms': extensions.ajoute_serveurs(str(d['configuration']), nom, str(d.get('prives', '')))}
    elif a == 'activer':
        extensions.active(genre, nom, d['actif'] is True)
    elif a == 'valeurs':
        extensions.valeurs(d['valeurs'])
    elif a != 'relancer':
        raise ValueError('action')
    if a == 'relancer':
        c.ligne.signature = None
    c.extensions_changees()
    return r


GETS = {
    '/api/tout': lambda c, q: {**c.tout(), 'page': _page()},
    '/api/etat': lambda c, q: c.etat(),
    '/api/echanges': lambda c, q: {'L': c.echanges(60, int(q['avant']))},
    '/api/projets': lambda c, q: {'L': projets.fiches(), 'racines': [str(r) for r in config.racines()]},
    '/api/projet': lambda c, q: projets.detail(_connu(q['chemin'])),
    '/api/diff': lambda c, q: {'diff': projets.diff(_connu(q['chemin']), q.get('fichier'))},
    '/api/execution': lambda c, q: c.executions.sortie(int(q['id'])),
    '/api/executions': lambda c, q: {'L': c.base.lis('select id,t,fin,projet,nom,commande,code,verdict from executions order by id desc limit 60')},
    '/api/activite': lambda c, q: {'L': c.activite(int(q['avant']) if q.get('avant') else None)},
    '/api/tache': lambda c, q: c.taches.detail(int(q['id'])),
    '/api/aide': lambda c, q: {'L': manuel.chapitres()},
    '/api/memoire': lambda c, q: {'texte': consignes.memoire()},
    '/api/modeles': lambda c, q: {'L': modeles.liste()},
    '/api/extensions': lambda c, q: c.extensions(),
    '/api/extensions/etat': lambda c, q: c.serveurs_etat(),
    '/api/extensions/catalogue': lambda c, q: {'L': extensions.catalogue(q.get('q', ''))[:40]},
    '/api/extensions/texte': lambda c, q: {'texte': extensions.texte(q['nom'])},
    '/api/diagnostic': lambda c, q: c.diagnostic(),
    '/api/vocabulaire': lambda c, q: {'L': [p.name for p in projets.liste()[:25]]},
}
POSTS = {
    '/api/question': _question,
    '/api/entendu': lambda c, d: c.entend(str(d['texte']), 'VOIX'),
    '/api/voix': lambda c, d: c.voix_dit(d['etat'], str(d.get('detail', ''))[:200]),
    '/api/parler': _parler,
    '/api/dire': lambda c, d: c.annonce(str(d['texte'])[:2000]),
    '/api/regard/fermer': lambda c, d: _ferme_regard(c),
    '/api/stop': lambda c, d: {'coupe': c.arrete_tout()},
    '/api/permission': lambda c, d: {'fait': c.droits.reponds(int(d['id']), d['accord'] is True)},
    '/api/reglages': _reglages,
    '/api/projet': _projet,
    '/api/projets': lambda c, d: {'n': len(projets.liste(True))},
    '/api/editeur': lambda c, d: {'avec': c.ouvre_editeur(_connu(d['chemin']))},
    '/api/dossier': lambda c, d: systeme.ouvre(str(_connu(d['chemin']))),
    '/api/commande': lambda c, d: projets.garde_commande(_connu(d['chemin']), str(d['nom']).strip()[:40] or 'commande', str(d.get('commande', '')).strip()[:1000]),
    '/api/lancer': lambda c, d: c.executions.lance(_connu(d['chemin']), str(d['nom'])).fiche(),
    '/api/arreter': lambda c, d: {'fait': c.executions.arrete(int(d['id']))},
    '/api/tache': lambda c, d: {'id': c.taches.lance(str(d['consigne'])[:20000], _connu(d['chemin']))},
    '/api/tache/reprendre': lambda c, d: {'id': c.taches.reprend(int(d['id']), str(d.get('precision', '')))},
    '/api/tache/arreter': lambda c, d: {'fait': c.taches.arrete(int(d['id']))},
    '/api/note': _note,
    '/api/rappel': _rappel,
    '/api/memoire': _memoire,
    '/api/oublier': lambda c, d: c.oublie_conversation(),
    '/api/service': _service,
    '/api/installer': lambda c, d: c.installation.lance(*map(str, d.get('etapes') or [d['etape']])),
    '/api/connexion': lambda c, d: c.connexion.ouvre(),
    '/api/extension': _extension,
    '/api/outil': lambda c, d: {'r': c.outil(str(d['nom']), d.get('a') or {}, str(d.get('origine', 'conversation')))},
}


class Demande(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version, sys_version = 'Claudia', ''

    def log_message(self, *a):
        pass

    def repond(self, code, corps=b'', genre='application/json; charset=utf-8', **entetes):
        if len(corps) > 1400 and 'gzip' in (self.headers.get('Accept-Encoding') or '') and not genre.startswith('image/png'):
            corps = gzip.compress(corps, 5)
            entetes['Content_Encoding'] = 'gzip'
        self.send_response(code)
        for n, v in {'Content-Type': genre, 'Content-Length': str(len(corps)), 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'Cache-Control': 'no-store', **{k.replace('_', '-'): v for k, v in entetes.items()}}.items():
            self.send_header(n, v)
        self.end_headers()
        self.wfile.write(corps)

    def json(self, x, code=200):
        self.repond(code, json.dumps(x, ensure_ascii=False).encode('utf8'))

    def permis(self):
        "Bon hote, bonne origine, bonne cle."
        s = self.server
        if self.headers.get('Host') not in s.hotes or self.headers.get('Origin') not in (None, *(f'http://{h}' for h in s.hotes)) or self.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
            return False
        c = dict(x.strip().split('=', 1) for x in (self.headers.get('Cookie') or '').split(';') if '=' in x)
        return hmac.compare_digest((self.headers.get('X-Claudia-Cle') or c.get(s.temoin, '')).encode(), s.cle.encode())

    def do_GET(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/' and q.get('cle') and self.headers.get('Host') in self.server.hotes and hmac.compare_digest(q['cle'].encode(), self.server.cle.encode()):
            vue = q.get('vue', '') if re.fullmatch(r'[a-z]{0,12}(?:/[a-z0-9]{1,20})?', q.get('vue', '')) else ''
            return self.repond(HTTPStatus.SEE_OTHER, Location='/' + (f'#{vue}' if vue else ''), Set_Cookie=f'{self.server.temoin}={self.server.cle}; Path=/; HttpOnly; SameSite=Strict')
        if not self.permis():
            return self.repond(HTTPStatus.FORBIDDEN, tr('Ouvre le dashboard avec « claudia ouvrir ».', 'Open the dashboard with "claudia open".').encode('utf8'), 'text/plain; charset=utf-8')
        if u.path == '/api/flux':
            return self.flux(q.get('role') if q.get('role') in ('voix', 'bulle') else 'page')
        if u.path in GETS:
            return self.essaie(lambda: self.json(GETS[u.path](self.server.coeur, q)))
        nom = 'index.html' if u.path == '/' else u.path[1:]
        if re.fullmatch(r'[a-z]+\.(html|css|js|svg|webmanifest)', nom):
            return self.fichier(PAGE / nom)
        self.repond(HTTPStatus.NOT_FOUND)

    def fichier(self, p):
        try:
            corps = p.read_bytes()
        except OSError:
            return self.repond(HTTPStatus.NOT_FOUND)
        g = {'.js': 'text/javascript', '.svg': 'image/svg+xml', '.webmanifest': 'application/manifest+json'}.get(p.suffix) or mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
        marque = f'"{p.stat().st_mtime_ns:x}"'
        if self.headers.get('If-None-Match') == marque:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.end_headers()
            return
        self.repond(200, corps, g + '; charset=utf-8', Cache_Control='no-cache', ETag=marque, Content_Security_Policy=POLITIQUE)

    def do_POST(self):
        chemin = urlsplit(self.path).path
        limite = IMAGE_MAX if chemin == '/api/question' else CORPS_MAX
        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = -1
        if not 0 <= n <= limite or not self.permis() or (self.headers.get('Content-Type') or '').split(';')[0] != 'application/json':
            self.close_connection = True
            return self.repond(HTTPStatus.FORBIDDEN)
        corps = self.rfile.read(n)
        f = POSTS.get(chemin)
        if not f:
            return self.repond(HTTPStatus.NOT_FOUND)

        def fait():
            d = json.loads(corps or b'{}')
            if not isinstance(d, dict):
                raise ValueError('objet attendu')
            r = f(self.server.coeur, d)
            self.json(r if isinstance(r, dict) else {'ok': True})
        self.essaie(fait)

    def essaie(self, f):
        try:
            f()
        except (BrokenPipeError, ConnectionError):
            self.close_connection = True
        except (KeyError, TypeError):
            self.json({'erreur': tr('Demande incomprise.', 'Bad request.')}, 400)
        except (ValueError, OSError) as x:
            self.json({'erreur': str(x)[:400] or tr('Demande incomprise.', 'Bad request.')}, 400)
        except Exception as x:
            self.server.coeur.log(f'erreur {urlsplit(self.path).path} {x!r}')
            self.json({'erreur': tr('Quelque chose a échoué. Le détail est dans coeur.log.', 'Something failed. See coeur.log.')}, 500)

    def flux(self, role):
        c = self.server.coeur
        q = c.bus.abonne(role)
        self.close_connection = True
        try:
            self.send_response(200)
            for n, v in (('Content-Type', 'text/event-stream; charset=utf-8'), ('Cache-Control', 'no-store'), ('Connection', 'close')):
                self.send_header(n, v)
            self.end_headers()
            self.wfile.write(b': bonjour\n\n')
            if role != 'page':
                c.dit_etat()
            else:
                self.wfile.write(f'event: etat\ndata: {json.dumps(c.etat(), ensure_ascii=False)}\n\n'.encode('utf8'))
            while not self.server.fini:
                try:
                    genre, x = q.get(timeout=8)
                    L = [f'event: {genre}\ndata: {x}\n\n']
                    while len(L) < 200:
                        try:
                            genre, x = q.get_nowait()
                        except queue.Empty:
                            break
                        L.append(f'event: {genre}\ndata: {x}\n\n')
                    self.wfile.write(''.join(L).encode('utf8'))
                except queue.Empty:
                    self.wfile.write(b': la\n\n')
                self.wfile.flush()
        except OSError:
            pass
        finally:
            c.bus.quitte(q)
            if role != 'page':
                c.dit_etat()


class Serveur(ThreadingHTTPServer):
    daemon_threads, allow_reuse_address = True, not systeme.WINDOWS

    def __init__(self, coeur, port=config.PORT, cle=None):
        try:
            super().__init__(('127.0.0.1', port), Demande)
        except OSError:
            super().__init__(('127.0.0.1', 0), Demande)  # port deja pris
        self.coeur, self.fini, self.cle = coeur, False, cle or secrets.token_urlsafe(32)
        n = self.server_address[1]
        self.hotes, self.temoin = (f'127.0.0.1:{n}', f'localhost:{n}'), f'claudia_{n}'

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def annonce(s):
    "Ecrit ou trouver le serveur, dans un fichier que seule la personne peut lire."
    d = os.open(INFOS + '.tmp', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(d, 'w', encoding='utf8') as f:
        json.dump({'port': s.server_address[1], 'cle': s.cle, 'pid': os.getpid()}, f)
    os.replace(INFOS + '.tmp', INFOS)


def main():
    from claudia import client
    from claudia.coeur import Coeur
    if client.demande('/api/etat', delai=2):
        raise SystemExit(tr('Claudia tourne déjà.', 'Claudia is already running.'))
    try:
        cle = client.infos()['cle']  # la meme d'un demarrage a l'autre : une page ouverte se reconnecte seule
    except (OSError, ValueError, KeyError, TypeError):
        cle = None
    c = Coeur()
    s = Serveur(c, cle=cle if isinstance(cle, str) and len(cle) >= 40 else None)
    annonce(s)
    c.demarre()

    def fin(*_):
        s.fini = True
        threading.Thread(target=s.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, fin)
    signal.signal(signal.SIGINT, fin)
    print('pret', flush=True)
    s.serve_forever()
    c.ferme()


if __name__ == '__main__':
    main()

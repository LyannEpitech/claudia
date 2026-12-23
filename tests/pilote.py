"""Un Chrome sans fenetre, pilote par son port de controle (DevTools) avec la bibliotheque standard seulement."""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path

from claudia import systeme


def chrome():
    if systeme.WINDOWS:
        for base in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
            p = Path(os.environ.get(base, ''), 'Google/Chrome/Application/chrome.exe')
            if p.is_file():
                return str(p)
    from claudia.__main__ import navigateur
    return navigateur()


class Pilote:
    "Un Chrome sans fenetre, et les messages echanges avec lui."

    def __init__(self, exe):
        # Chromium en paquet Snap ne peut ecrire que dans son propre dossier
        snap = Path.home() / 'snap/chromium/common'
        self.dossier = tempfile.mkdtemp(dir=snap if exe.startswith('/snap/') and snap.is_dir() else None)
        self.p = subprocess.Popen([exe, '--headless=new', '--no-sandbox', '--no-first-run', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', f'--user-data-dir={self.dossier}',
                                   '--window-size=1200,760', '--remote-debugging-port=0', 'about:blank'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.n, self.evenements, self.s = 0, [], None
        port, fin = Path(self.dossier, 'DevToolsActivePort'), time.time() + 40
        while not (port.exists() and port.read_text().count('\n')):
            if time.time() > fin:
                self.ferme()
                raise AssertionError('le navigateur ne demarre pas')
            time.sleep(.1)
        n, chemin = port.read_text().split('\n')[:2]
        self.s = socket.create_connection(('127.0.0.1', int(n)), 10)
        self.s.sendall(f'GET {chemin} HTTP/1.1\r\nHost: 127.0.0.1:{n}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\n'
                       f'Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\n\r\n'.encode())
        self.f = self.s.makefile('rb')
        assert b' 101 ' in self.f.readline()
        while self.f.readline().strip():
            pass

    def _lit(self):
        x = b''
        while True:
            a, b = self.f.read(2)
            n = b & 127
            n = struct.unpack('>H', self.f.read(2))[0] if n == 126 else struct.unpack('>Q', self.f.read(8))[0] if n == 127 else n
            x += self.f.read(n)
            if a & 128:
                return json.loads(x)

    def demande(self, methode, session=None, **k):
        self.n += 1
        d = json.dumps({'id': self.n, 'method': methode, 'params': k, **({'sessionId': session} if session else {})}).encode()
        n = bytes([254, *struct.pack('>H', len(d))]) if len(d) > 125 else bytes([128 | len(d)])
        self.s.sendall(b'\x81' + n + bytes(4) + d)  # masque nul : permis, et plus simple
        while True:
            r = self._lit()
            if r.get('id') == self.n:
                assert 'error' not in r, r
                return r['result']
            self.evenements.append(r)

    def ouvre(self, adresse):
        "Ouvre une page neuve et rend sa session."
        c = self.demande('Target.createTarget', url='about:blank')['targetId']
        s = self.demande('Target.attachToTarget', targetId=c, flatten=True)['sessionId']
        self.demande('Runtime.enable', s)
        self.demande('Page.enable', s)
        self.demande('Page.navigate', s, url=adresse)
        return s

    def calcule(self, session, js):
        return self.demande('Runtime.evaluate', session, expression=js, returnByValue=True)['result'].get('value')

    def erreurs(self, session):
        "Exceptions non rattrapees, et console.error."
        L = []
        for e in self.evenements:
            if e.get('sessionId') == session and e['method'] == 'Runtime.exceptionThrown':
                d = e['params']['exceptionDetails']
                L.append((d.get('exception') or {}).get('description') or d['text'])
            elif e.get('sessionId') == session and e['method'] == 'Runtime.consoleAPICalled' and e['params']['type'] == 'error':
                L.append(' '.join(str(a.get('description') or a.get('value')) for a in e['params']['args']))
        return L

    def ferme(self):
        try:
            self.demande('Browser.close')
            self.p.wait(10)
        except (OSError, AttributeError, ValueError, AssertionError, subprocess.TimeoutExpired):
            systeme.tue(self.p.pid)
        if self.s:
            self.f.close()
            self.s.close()
        for _ in range(20):  # Windows garde les fichiers un instant
            shutil.rmtree(self.dossier, ignore_errors=True)
            if not os.path.exists(self.dossier):
                break
            time.sleep(.2)

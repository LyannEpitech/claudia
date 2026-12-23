"""Minuteurs et rappels, gardes dans la base : ils survivent a un redemarrage."""
import threading
import time

from claudia.config import tr


class Rappels:
    def __init__(self, base, bus, sonne):
        self.base, self.bus, self.sonne, self.reveil, self.fini = base, bus, sonne, threading.Event(), False

    def demarre(self):
        threading.Thread(target=self._boucle, daemon=True).start()

    def ajoute(self, quand, texte):
        if quand > time.time() + 366 * 86400:
            raise ValueError(tr('Trop loin : un an au plus.', 'Too far: one year at most.'))
        i = self.base.ajoute('rappels', quand=quand, texte=texte.strip()[:500])
        self.change()
        return i

    def change(self):
        self.reveil.set()
        self.bus.dit('rappels', L=self.liste())

    def liste(self):
        return self.base.lis('select * from rappels where fait=0 order by quand limit 200')

    def enleve(self, i):
        r = self.base.enleve('rappels', i)
        self.change()
        return r

    def _boucle(self):
        while not self.fini:
            L = self.base.lis('select * from rappels where fait=0 order by quand limit 1')
            attente = min(L[0]['quand'] - time.time(), 30) if L else 30  # 30 s au plus : l'horloge peut sauter apres une veille
            if attente > 0:
                self.reveil.wait(attente)
                self.reveil.clear()
                continue
            r = L[0]
            self.base.change('rappels', r['id'], fait=1)
            retard = time.time() - r['quand']
            self.sonne(r['texte'] + (tr(' (en retard : le PC était éteint ou en veille)', ' (late: the PC was off or asleep)') if retard > 300 else ''))
            self.bus.dit('rappels', L=self.liste())

    def ferme(self):
        self.fini = True
        self.reveil.set()

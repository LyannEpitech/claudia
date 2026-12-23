"""Evenements du coeur, envoyes a tout ce qui ecoute : dashboard, service vocal, bulle."""
import json
import queue
import threading


class Bus:
    def __init__(self):
        self.files, self.verrou = {}, threading.Lock()

    def abonne(self, role='page'):
        q = queue.Queue(2000)
        with self.verrou:
            self.files[q] = role
        return q

    def quitte(self, q):
        with self.verrou:
            self.files.pop(q, None)

    def presents(self, role):
        with self.verrou:
            return sum(r == role for r in self.files.values())

    def dit(self, genre, _role=None, **d):
        "Envoie a tous, ou aux seuls abonnes d'un role. Un abonne bloque perd des messages, il ne bloque personne."
        x = (genre, json.dumps(d, ensure_ascii=False))
        with self.verrou:
            L = [q for q, r in self.files.items() if _role in (None, r)]
        for q in L:
            try:
                q.put_nowait(x)
            except queue.Full:
                pass
        return len(L)

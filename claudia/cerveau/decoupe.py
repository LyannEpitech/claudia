"""Separe ce que Claude ecrit en deux : les phrases a dire, au fil de l'ecriture, et la fiche a afficher.

Claude ecrit d'abord ses phrases, puis, s'il le faut, une ligne « ### Titre » suivie de lignes « libelle | texte ».
Une phrase part des que sa fin est sure : la voix commence avant la fin de la reponse."""
import re

FIN = re.compile(r'[.!?…]+["»)]*(?=\s)|\n')
ABREGE = re.compile(r'(?:\b(?:M|Mme|Mlle|Dr|env|max|min|cf|etc|n°|no)|(?:^|\s)[A-Z])\.$')
VOIX_MAX = 320  # au-dela, la suite s'affiche au lieu d'etre dite


def propre(x):
    "Texte pret a etre dit : sans mise en forme ni symbole."
    x = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', x)
    x = re.sub(r'[_>|]+', ' ', re.sub(r'[*`#]+', '', x))
    x = re.sub('[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]', '', x)
    return re.sub(r'\s+', ' ', x).strip(' -•')


class Decoupe:
    def __init__(self):
        self.tampon, self.dits, self.trop, self.ecran = '', 0, [], None

    def ajoute(self, morceau):
        "Phrases completes, pretes a etre dites."
        self.tampon += morceau
        return self._phrases(False)

    def fin(self):
        "Derniere phrase, quand Claude a fini."
        return self._phrases(True)

    def _phrases(self, tout):
        if self.ecran is not None:
            self.ecran += self.tampon
            self.tampon = ''
            return []
        m = re.search(r'(?:^|\n)[ \t]*###', self.tampon)
        reste = None
        if m:
            reste, self.tampon, tout = self.tampon[m.end():], self.tampon[:m.start()], True
        sortie, debut = [], 0
        for f in FIN.finditer(self.tampon):
            x = self.tampon[debut:f.end()]
            if not ABREGE.search(x.strip()):
                sortie.append(x)
                debut = f.end()
        self.tampon = self.tampon[debut:]
        if tout:
            sortie.append(self.tampon)
            self.tampon = ''
        if m:
            self.ecran = reste
        return [y for y in map(self._dire, sortie) if y]

    def _dire(self, x):
        x = propre(x)
        if not re.search(r'\w', x):
            return ''
        if self.dits and self.dits + len(x) > VOIX_MAX:
            self.trop.append(x)
            return ''
        self.dits += len(x)
        return x

    def fiche(self):
        "(titre, [[libelle, texte], ...]) ou None."
        lignes = [x.strip(' -•\t') for x in (self.ecran or '').splitlines()]
        titre = propre(lignes[0]) if lignes and lignes[0] else 'Claudia'
        L = [[propre(y) for y in x.split('|', 1)] if '|' in x else ['', propre(x)] for x in lignes[1:] if x and set(x) - set('|-: ')]
        L += [['', x] for x in self.trop]
        return (titre[:60], [[a[:40], b[:220]] for a, b in L][:10]) if L else None

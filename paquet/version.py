"""Le prochain numero. « 1.4 » vient de claudia/__init__.py, change a la main ; le dernier nombre suit les etiquettes Git."""
import re
import subprocess
from pathlib import Path


def suivante(actuelle, etiquettes):
    a, b, c = map(int, actuelle.split('.'))
    P = [int(m[1]) for e in etiquettes if (m := re.fullmatch(rf'v{a}\.{b}\.(\d+)', e))]
    return f'{a}.{b}.{max([c - 1, *P]) + 1}'


if __name__ == '__main__':
    r = Path(__file__).resolve().parent.parent
    v = re.search(r'__version__ = "([^"]+)"', (r / 'claudia' / '__init__.py').read_text(encoding='utf8'))[1]
    print(suivante(v, subprocess.run(['git', 'tag'], cwd=r, capture_output=True, text=True, check=True).stdout.split()))

"""Le prochain numero. « 1.4 » vient de claudia/__init__.py, change a la main ; le dernier nombre suit les etiquettes Git.

    python paquet/version.py             → 0.1.1
    python paquet/version.py unstable    → 0.1.1-unstable.3, avant la 0.1.1"""
import re
import subprocess
import sys
from pathlib import Path


def suivante(actuelle, etiquettes, instable=False):
    a, b, c = map(int, actuelle.split('.'))
    P = [int(m[1]) for e in etiquettes if (m := re.fullmatch(rf'v{a}\.{b}\.(\d+)', e))]
    v = f'{a}.{b}.{max([c - 1, *P]) + 1}'
    if instable:
        N = [int(m[1]) for e in etiquettes if (m := re.fullmatch(rf'v{re.escape(v)}-unstable\.(\d+)', e))]
        v += f'-unstable.{max([0, *N]) + 1}'
    return v


if __name__ == '__main__':
    r = Path(__file__).resolve().parent.parent
    v = re.search(r'__version__ = "([^"]+)"', (r / 'claudia' / '__init__.py').read_text(encoding='utf8'))[1]
    print(suivante(v, subprocess.run(['git', 'tag'], cwd=r, capture_output=True, text=True, check=True).stdout.split(), 'unstable' in sys.argv[1:]))

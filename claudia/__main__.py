"""La commande « claudia ». Chaque action a un nom francais et un nom anglais."""
import argparse
import os
import shutil
import subprocess
import sys
import time

from claudia import __version__, client, config, installation, services, systeme
from claudia.config import tr

ANGLAIS = {'start': 'demarrer', 'stop': 'arreter', 'status': 'etat', 'open': 'ouvrir', 'ask': 'demander', 'say': 'dire', 'talk': 'parler', 'install': 'installer', 'doctor': 'diagnostic', 'shortcut': 'raccourci', 'restart': 'relancer'}


def navigateur():
    if not systeme.WINDOWS:
        return next(filter(None, map(shutil.which, ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'brave-browser', 'microsoft-edge', 'microsoft-edge-stable', 'vivaldi'))), None)
    for base in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA'):
        for x in (('Google', 'Chrome', 'Application', 'chrome.exe'), ('Microsoft', 'Edge', 'Application', 'msedge.exe')):
            p = os.path.join(os.environ.get(base, ''), *x)
            if os.path.exists(p):
                return p


def fenetre(url):
    "Sous Linux, la fenetre WebKit du bureau. Renvoie False si elle n'est pas possible ici."
    c = ['/usr/bin/python3', '-Es', str(config.RACINE / 'claudia' / 'affichage' / 'fenetre.py')]
    muet = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL}
    if systeme.WINDOWS or not os.path.exists(c[0]) or subprocess.run([*c, '--essai'], **muet).returncode:
        return False
    subprocess.Popen(c, env={**os.environ, 'CLAUDIA_URL': url}, start_new_session=True, **muet)
    return True


def ouvrir(vue=''):
    if client.demande('/api/etat', delai=5) is None and services.demarrer(muet=True):
        dit(tr(f'Claudia ne démarre pas, voir {services.journal("coeur")}', f'Claudia does not start, see {services.journal("coeur")}'), 1)
    i = client.infos()
    url = f"http://127.0.0.1:{i['port']}/?cle={i['cle']}&vue={vue}"
    p = navigateur()
    if p:
        subprocess.Popen([p, f'--app={url}', '--window-size=1320,860'], **({} if systeme.WINDOWS else {'start_new_session': True}), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif not fenetre(url):
        import webbrowser
        webbrowser.open(url)


def dit(x, code=0):
    if sys.stderr is None or not sys.stderr.isatty():  # lance par un raccourci : pas de terminal
        systeme.notifie('Claudia', x)
    raise SystemExit(x if code else print(x))


def coeur(chemin, d):
    r = client.demande(chemin, d)
    if r is None:
        dit(tr("Claudia n'est pas lancée : « claudia demarrer ».", 'Claudia is not running: "claudia start".'), 1)
    if 'erreur' in r:
        dit(r['erreur'], 1)
    return r


def installer(etape=None):
    "Chaque telechargement est annonce et demande un oui. Une etape nommee est un accord."
    for n in installation.ETAPES:
        if etape and n != etape:
            continue
        print(installation.annonce(n))
        if not etape and input(tr('Télécharger ? (oui/non) ', 'Download? (yes/no) ')).strip().lower() not in ('oui', 'o', 'yes', 'y'):
            print(tr('Étape passée.', 'Step skipped.'))
            continue
        if subprocess.run(installation.commande(n), cwd=config.RACINE).returncode:
            dit(tr('Échec de cette étape.', 'This step failed.'), 1)
    print(tr('Terminé. « claudia diagnostic » dit ce qui manque.', 'Done. "claudia doctor" lists what is missing.'))


def diagnostic():
    r = client.demande('/api/diagnostic', delai=40)
    if r is None:
        from claudia.coeur import Coeur
        r = Coeur(':memory:').diagnostic()
    for x in r['L']:
        print('✓' if x['ok'] else '✗', f"{x['nom']:26}", x['detail'] if x['ok'] else '→ ' + x['faire'])
    raise SystemExit(0 if all(x['ok'] for x in r['L']) else 1)


def raccourci():
    "Entree dans le menu des applications (Linux), ou sur le Bureau (Windows)."
    icone = config.RACINE / 'claudia' / 'page' / 'icone.svg'
    if systeme.WINDOWS:
        s = "$r=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Claudia.lnk')); $r.TargetPath=$env:C_P; $r.Arguments='-m claudia ouvrir'; $r.WorkingDirectory=$env:C_D; $r.Save()"
        subprocess.run(['powershell', '-NoProfile', '-Command', s], env={**os.environ, 'C_P': sys.executable.replace('python.exe', 'pythonw.exe'), 'C_D': str(config.RACINE)}, check=True)
        return print(tr('Raccourci créé sur le Bureau.', 'Shortcut created on the Desktop.'))
    from pathlib import Path
    d = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share') / 'applications'
    d.mkdir(parents=True, exist_ok=True)
    q = lambda x: '"' + str(x).replace('\\', '\\\\').replace('"', '\\"') + '"'
    (d / 'claudia-assistante.desktop').write_text(f"[Desktop Entry]\nType=Application\nName=Claudia\nComment={tr('Assistante vocale', 'Voice assistant')}\nExec={q(sys.executable)} -m claudia ouvrir\nPath={config.RACINE}\nIcon={icone}\nTerminal=false\nCategories=Development;Utility;\n", encoding='utf8')
    print(tr('Claudia est dans le menu des applications.', 'Claudia is in the applications menu.'))


def main(a=None):
    for f in (sys.stdout, sys.stderr):  # « ✓ » dans un vieux terminal Windows ne doit pas tout arreter
        if f is not None:
            f.reconfigure(errors='replace')
    p = argparse.ArgumentParser(prog='claudia', description=tr('Assistante vocale, orientée code.', 'Voice assistant for people who code.'), formatter_class=argparse.RawDescriptionHelpFormatter, epilog=tr(
        '''actions :
  demarrer [service]   lance coeur, voix et bulle      ouvrir [page]   ouvre le dashboard
  arreter [service]    arrete tout                     etat            ce qui tourne
  demander "…"         pose une question               dire "…"        fait parler Claudia
  parler               commence ou finit d'ecouter (a lier a un raccourci clavier du bureau)
  installer [etape]    telecharge voix et transcription, avec ton accord
  diagnostic           ce qui est pret, ce qui manque  raccourci       ajoute Claudia au menu''',
        '''actions:
  start [service]      run core, voice and bubble      open [page]     open the dashboard
  stop [service]       stop everything                 status          what is running
  ask "…"              ask a question                  say "…"         make Claudia speak
  talk                 start or finish listening (bind it to a desktop shortcut)
  install [step]       download voice and transcription, with your consent
  doctor               what is ready, what is missing  shortcut        add Claudia to the menu'''))
    p.add_argument('action', nargs='?', default='ouvrir')
    p.add_argument('reste', nargs='*')
    p.add_argument('--version', action='version', version=__version__)
    x = p.parse_args(a)
    n, r = ANGLAIS.get(x.action, x.action), x.reste
    if n in ('demarrer', 'arreter', 'relancer') and set(r) - set(services.SERVICES):
        p.error(' '.join(services.SERVICES))
    if n == 'demarrer':
        raise SystemExit(1 if services.demarrer(r) else 0)
    elif n == 'arreter':
        services.arreter(r)
    elif n == 'relancer':
        services.arreter(r)
        services.demarrer(r)
    elif n == 'etat':
        services.etat()
    elif n == 'ouvrir':
        ouvrir(*r[:1])
    elif n == 'demander':
        t = time.time()
        coeur('/api/question', {'texte': ' '.join(r)})
        while True:  # la reponse arrive dans la conversation
            time.sleep(.2)
            e = client.demande('/api/tout')
            if e and not e['etat']['occupe'] and e['echanges'] and e['echanges'][-1]['qui'] == 'claudia' and e['echanges'][-1]['t'] > t:
                return print(e['echanges'][-1]['texte'])
            if time.time() - t > 900:
                dit(tr('Pas de réponse.', 'No answer.'), 1)
    elif n == 'dire':
        coeur('/api/dire', {'texte': ' '.join(r)})
    elif n == 'parler':
        coeur('/api/parler', {'bascule': True})
    elif n == 'installer':
        if r and r[0] not in installation.ETAPES:
            p.error(' '.join(installation.ETAPES))
        installer(*r[:1])
    elif n == 'diagnostic':
        diagnostic()
    elif n == 'raccourci':
        raccourci()
    else:
        p.error(tr(f'action inconnue : {x.action}', f'unknown action: {x.action}'))


if __name__ == '__main__':
    main()

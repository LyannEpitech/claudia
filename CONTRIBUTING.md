# Contribuer à Claudia

Merci de t'y intéresser. Une correction de faute, un test ou un retour d'essai sous Windows comptent autant qu'une fonction.

*English speakers are welcome: write issues and pull requests in English. Code, comments and commit messages are in French; a maintainer can help translate them.*

## Avant de commencer

- Un bug : ouvre une issue avec le modèle « Bug ». Retire tout ce qui est personnel (chemins, noms de projets, contenu de fichiers).
- Une idée : ouvre d'abord une issue, pour éviter d'écrire quelque chose qui ne sera pas repris.
- Une faille de sécurité : pas d'issue publique, voir [SECURITY.md](SECURITY.md).

## Mettre en place

Il faut Python 3.12 et Git. Claude Code n'est pas nécessaire pour les tests.

```bash
git clone https://github.com/LyannEpitech/claudia
```

```bash
cd claudia && python3 -m venv .venv && .venv/bin/pip install "numpy>=2,<3"
```

```bash
./scripts/essais.sh --navigateur
```

`--navigateur` ajoute les tests des pages, avec Chrome. Sous Windows : `$env:CLAUDIA_NAVIGATEUR=1; python -m unittest discover -s tests -t .`. Les tests remplacent Claude par un programme qui parle le même protocole : ils n'utilisent aucun compte. Ils travaillent dans un dossier temporaire, jamais dans tes données.

Pour lancer ta copie : `.venv/bin/python -m claudia demarrer`. Elle partage les données (`~/.local/share/claudia`) et le port de l'app installée : arrête l'autre d'abord.

## Branches

| Branche | Rôle |
|---|---|
| `dev` | la branche par défaut : les pull requests arrivent ici, et chaque arrivée crée une version instable |
| `main` | ce qui est publié. Seule `dev` y est fusionnée, et chaque arrivée crée une version stable |

1. Pars de `dev` : `git switch -c ma-correction dev`.
2. Fais une pull request vers `dev`, sur un seul sujet.
3. Le contrôle « Tout est bon » doit être vert : tests, installation depuis les sources, app Linux et app Windows installées puis retirées.
4. Elle est fusionnée en un seul commit : soigne son titre, il apparaît dans les notes de version.

## Règles du code

- Code, commentaires et commits en français. Tout texte montré à la personne passe par `tr(fr, en)` en Python ou `t(fr, en)` dans la page.
- Le cœur, le dashboard et la bulle n'utilisent que la bibliothèque standard. Pas d'étape de construction pour les pages.
- Aucune clé API : seul le compte Claude Code de la personne sert.
- Toute nouvelle action de Claude passe par `claudia/cerveau/droits.py`, avec un test. Ce qui élargit ses pouvoirs demande toujours un accord.
- Aucun texte extérieur dans `innerHTML`. Le serveur reste sur `127.0.0.1`.
- Rien de ce qui est dit n'est écrit dans un journal, aucun son n'est enregistré, aucune statistique n'est envoyée.
- Un téléchargement est annoncé avec sa taille et demande un accord.
- Une fonction, un réglage ou un bouton nouveau se documente dans `claudia/manuel/fr.md` **et** `en.md` : Claudia s'en sert pour répondre.

## Versions

`claudia/__init__.py` contient la version de départ, par exemple `0.2.0`. Le dernier nombre augmente seul à chaque publication ; pour passer à `0.3`, on change ce fichier dans une pull request.

Les versions instables s'appellent `0.1.1-unstable.1`, `0.1.1-unstable.2`… et précèdent la `0.1.1`. GitHub les marque « Pre-release » : les liens de téléchargement du README restent sur la version stable.

`python paquet/construire.py 0.0.1` construit l'app du système courant dans `dist/`. Il télécharge un Python autonome (22 à 31 Mo) et les bibliothèques. Sous Windows, il faut Inno Setup 6.

## Licence

En contribuant, tu acceptes que ton travail soit publié sous [GPL-3.0](LICENSE).

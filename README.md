# Claudia

Une assistante vocale pour ton ordinateur, orientée code. Tu lui parles, elle travaille dans tes projets et te répond à voix haute. Linux et Windows.

![Le dashboard](site/dashboard.webp)

Elle trouve tes projets, lance leurs tests, corrige, cherche, tient tes notes et tes rappels, et confie les travaux longs à des sessions en arrière-plan. Le raisonnement passe par **Claude Code**, avec ton propre compte. La voix est traitée sur ton PC.

## Installer

Il faut Python 3.12 ou plus récent, Git, et [Claude Code](https://code.claude.com/docs) connecté (`claude auth login`).

Linux :

```bash
./scripts/installer.sh
```

Windows :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\installer.ps1
```

Chaque téléchargement est annoncé avec sa taille et attend un oui : bibliothèques (450 Mo installées), voix Piper (63 Mo), transcription Whisper (465 Mo). Tu peux tout refuser : le dashboard et les réponses écrites marchent sans.

## Utiliser

| Commande | Effet |
|---|---|
| `claudia demarrer` | lance le cœur, la voix et la bulle |
| `claudia ouvrir` | ouvre le dashboard |
| `claudia parler` | commence ou finit d'écouter, à lier à un raccourci clavier du bureau |
| `claudia demander "…"` | pose une question depuis le terminal |
| `claudia diagnostic` | dit ce qui est prêt et ce qui manque |
| `claudia arreter` | arrête tout |

Chaque commande a aussi un nom anglais (`start`, `open`, `talk`, `ask`, `doctor`, `stop`). Sous Windows : `.venv\Scripts\python -m claudia …`.

Pour parler : le bouton du dashboard, la touche à gauche du 1 maintenue, `claudia parler`, ou le mot « Claudia » si tu l'actives dans les réglages. Sous Wayland, la touche ne marche que devant une fenêtre X11 : préfère un raccourci du bureau.

Ces ordres sont immédiats, sans Claude : *lance les tests, passe sur le projet X, état du projet, rappelle-moi dans 10 minutes de…, prends note…, quelle heure est-il, répète, stop, mode lecture seule, coupe le micro.*

## Permissions

| Mode | Ce qui se passe |
|---|---|
| **Libre** (au départ) | elle agit tout de suite, mais demande avant l'irréversible |
| **Demander** | elle demande avant chaque modification et chaque commande ; les simples lectures passent |
| **Lecture seule** | elle ne modifie rien |

On répond « oui » ou « non », ou d'un clic. Sans réponse au bout de dix minutes, c'est non.

La demande avant l'irréversible reconnaît les commandes courantes : supprimer, pousser, publier, installer, écrire hors du projet, lire un `.env` ou une clé. **C'est un filet contre une phrase mal comprise, pas un bac à sable.** Un script lancé par une commande anodine peut faire autre chose. Garde tes projets sous Git.

Les réglages, hooks et autorisations de ton Claude Code ne sont pas repris. Le `CLAUDE.md` ou `AGENTS.md` du projet l'est. Tes serveurs MCP ne sont ouverts que si tu les coches.

## Modèles et effort

Réglages, Claude : tous les modèles ouverts à ton compte, versions précédentes comprises, avec les niveaux d'effort que chacun accepte (`low`, `medium`, `high`, `xhigh`, `max`). La conversation et les tâches de fond ont chacune leur choix.

La liste vient de Claude Code : un nouveau modèle apparaît quand Claude Code est à jour. Si plusieurs versions sont installées, Claudia prend la plus récente, y compris celle de l'application Claude. `CLAUDIA_CLAUDE` impose un programme précis.

À la voix : « passe sur Opus », « utilise Opus 4.8 », « utilise Fable pour les tâches de fond », « mets l'effort au maximum », « quel modèle utilises-tu ? ».

## Vie privée

- Le son ne quitte pas le PC et n'est jamais enregistré.
- Le texte de tes demandes, et les fichiers que Claude lit, vont à Anthropic avec ton compte. Aucun autre service, aucune statistique.
- Le dashboard n'écoute que sur `127.0.0.1` et demande une clé locale.
- Tout est dans `~/.local/share/claudia` (Windows : `%LOCALAPPDATA%\Claudia`) : conversation, notes, réglages, mémoire. L'activité de plus de 90 jours s'efface.

## Mesures

Sur un portable Intel Core Ultra 7 255U, sans carte graphique, décembre 2026 :

| | |
|---|---|
| Transcription d'une phrase de 3 à 5 s | 0,7 à 0,8 s |
| Première phrase de réponse (Sonnet, réflexion courte) | 0,8 à 1,2 s, sur 5 questions |
| Mémoire | cœur 16 Mo, bulle 15 Mo, voix 650 Mo |
| Processeur au repos, micro fermé | moins de 1 % d'un cœur |

## Comment c'est fait

```
micro ─► voix (Whisper, Piper) ─┐                    ┌─► Claude Code ─► outils de Claudia
dashboard ──────────────────────┼─► cœur (127.0.0.1) ┼─► commandes des projets
bulle à l'écran ────────────────┘                    └─► tâches de fond, rappels, SQLite
```

| Fichier | Rôle |
|---|---|
| `claudia/coeur.py`, `serveur.py` | relie tout ; serveur local et sa protection |
| `claudia/reflexes.py` | ordres immédiats |
| `claudia/cerveau/` | session Claude, permissions, consignes, outils |
| `claudia/projets.py`, `executions.py`, `taches.py` | projets, commandes, travail de fond |
| `claudia/voix/`, `affichage/` | micro, transcription, voix ; bulle |
| `claudia/page/` | dashboard, sans étape de construction |
| `site/` | page de présentation, statique |

Le cœur, le dashboard et la bulle n'utilisent que la bibliothèque standard de Python.

## Tester

```bash
./scripts/essais.sh --navigateur
```

Les tests remplacent Claude par un programme qui parle le même protocole : ils ne consomment rien. `python scripts/captures.py` refait les images de la présentation.

## Limites connues

- Sous GNOME Wayland sans outil de capture, « regarde mon écran » ne marche pas. Glisse une image dans le dashboard à la place.
- Whisper se trompe parfois sur les mots anglais. Ajoute les tiens dans Réglages, Mots à reconnaître.
- Windows est couvert par les tests automatiques, pas encore par un essai à la voix.

## Licence

GPL-3.0. Projet indépendant : Claude et Claude Code sont des produits d'Anthropic, qui n'est pas lié à ce projet.

# Claudia

Une assistante vocale pour ton ordinateur, orientée code. Tu lui parles, elle travaille dans tes projets et te répond à voix haute. Linux et Windows.

![Le dashboard](site/dashboard.webp)

Elle trouve tes projets, lance leurs tests, corrige, cherche, tient tes notes et tes rappels, et confie les travaux longs à des sessions en arrière-plan. Le raisonnement passe par **Claude Code**, avec ton propre compte. La voix est traitée sur ton PC.

## Installer

Télécharge l'app et ouvre-la. À partir de la 0.1.1, un assistant installe au premier lancement ce qui manque (Claude Code, Git, voix, transcription), avec ton accord, puis ouvre la connexion à ton compte Claude. Il faut un abonnement Claude payant.

| Système | Fichier | Ensuite |
|---|---|---|
| Windows 10 et 11 | [Claudia-Windows-x64.exe](https://github.com/LyannEpitech/claudia/releases/latest/download/Claudia-Windows-x64.exe) | ouvre-le ; aucun droit d'administrateur |
| Ubuntu, Debian | [Claudia-Linux-x64.deb](https://github.com/LyannEpitech/claudia/releases/latest/download/Claudia-Linux-x64.deb) | `sudo apt install ./Claudia-Linux-x64.deb` |
| Autres Linux | [Claudia-Linux-x64.tar.gz](https://github.com/LyannEpitech/claudia/releases/latest/download/Claudia-Linux-x64.tar.gz) | décompresse, puis `./claudia/claudia ouvrir` |

L'app contient son propre Python. La voix (63 Mo) et la transcription (465 Mo) se téléchargent depuis l'assistant, quand tu le décides. L'installateur Windows n'est pas signé : Windows peut afficher un avertissement. Chaque [release](https://github.com/LyannEpitech/claudia/releases/latest) donne les empreintes et une preuve d'origine.

Pour essayer les nouveautés avant tout le monde, prends la dernière version marquée « Pre-release » dans [toutes les versions](https://github.com/LyannEpitech/claudia/releases). Elle peut contenir des erreurs.

*In English: Claudia is a voice assistant for people who code, for Linux and Windows. The app and its help are fully available in English; it follows your system language.*

### Depuis les sources

Il faut aussi Python 3.12 ou plus récent, Git, et [Claude Code](https://code.claude.com/docs) connecté (`claude auth login`).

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
| `claudia arreter` | arrête l'app ; les tâches de fond continuent |
| `claudia arreter tout` | les coupe aussi, elles pourront reprendre |

Chaque commande a aussi un nom anglais (`start`, `open`, `talk`, `ask`, `doctor`, `stop`). Depuis les sources sous Windows : `.venv\Scripts\python -m claudia …`.

Pour parler : le bouton du dashboard, la touche à gauche du 1 maintenue, `claudia parler`, ou le mot « Claudia » si tu l'actives dans les réglages. Sous Wayland, la touche ne marche que devant une fenêtre X11 : préfère un raccourci du bureau.

Ces ordres sont immédiats, sans Claude : *lance les tests, passe sur le projet X, état du projet, rappelle-moi dans 10 minutes de…, prends note…, quelle heure est-il, répète, stop, mode lecture seule, coupe le micro.*

## Elle se pilote elle-même

Tout ce que fait le dashboard, Claudia peut le faire quand tu le lui demandes : lire le détail d'une tâche de fond en cours, l'arrêter, changer un réglage, relancer sa voix, retrouver ce qui s'est dit, effacer la conversation, chercher ce qui ne va pas.

« Comment je fais pour… ? » : elle lit sa propre documentation (`claudia/manuel/`, la même que la page **Aide**) avant de répondre, puis ouvre la bonne page. Les tests vérifient que les réglages, les commandes, les ordres vocaux et les principaux boutons cités existent.

Ce qui élargit ses pouvoirs (mode plus permissif, garde-fou retiré, micro ouvert, nouvelle commande de projet, téléchargement) demande ton accord dans tous les modes dès que la demande passe par Claude.

## Permissions

| Mode | Ce qui se passe |
|---|---|
| **Libre** (au départ) | elle agit tout de suite, mais demande avant l'irréversible |
| **Demander** | elle demande avant chaque modification et chaque commande ; les simples lectures passent |
| **Lecture seule** | elle ne modifie rien |

On répond « oui » ou « non », ou d'un clic. Sans réponse au bout de dix minutes, c'est non.

La demande avant l'irréversible reconnaît les commandes courantes : supprimer, pousser, publier, installer, écrire hors du projet, lire un `.env` ou une clé. **C'est un filet contre une phrase mal comprise, pas un bac à sable.** Un script lancé par une commande anodine peut faire autre chose. Garde tes projets sous Git.

Les réglages, hooks et autorisations de ton Claude Code ne sont pas repris. Le `CLAUDE.md` ou `AGENTS.md` du projet l'est. Skills, plugins et serveurs MCP ne servent que si tu les ajoutes à Claudia.

## Extensions

Page **Extensions** du dashboard, ou à la voix : « installe le plugin… », « crée une skill pour… », « mets en pause la skill… », « supprime le serveur… ».

- **Skills et plugins** : un lien GitHub, un dossier, une archive `.zip` ou `.skill`, le catalogue de ton Claude Code, ou une skill écrite sur place. Claudia montre ce que la source contient et sa taille avant de télécharger.
- **Serveurs MCP** : colle une adresse, une commande, un bloc JSON ou une ligne `claude mcp add …`. La page montre l'état du serveur, ses outils, et ouvre la connexion au service si besoin.
- Tout se met en pause ou se supprime, et compte dès la question suivante. Ton Claude Code n'est pas modifié : Claudia travaille sur une copie.

À l'ajout, Claudia retire ce qui passerait outre tes permissions : autorisations accordées d'avance (`allowed-tools`), hooks, programmes et réglages d'un plugin. À la voix, tout ajout ou suppression demande ton accord, même en mode libre. Avec le garde-fou, elle demande aussi avant de lancer le script d'une extension ou d'utiliser un outil MCP dont le nom annonce un envoi, une publication, un paiement ou une suppression.

Une skill reste un texte que Claude suit, et un serveur MCP local est un programme qui tourne avec tes droits : n'ajoute que ce en quoi tu as confiance.

## Modèles et effort

Réglages, Claude : tous les modèles ouverts à ton compte, versions précédentes comprises, avec les niveaux d'effort que chacun accepte (`low`, `medium`, `high`, `xhigh`, `max`). La conversation et les tâches de fond ont chacune leur choix.

La liste vient de Claude Code : un nouveau modèle apparaît quand Claude Code est à jour. Si plusieurs versions sont installées, Claudia prend la plus récente, y compris celle de l'application Claude. `CLAUDIA_CLAUDE` impose un programme précis.

À la voix : « passe sur Opus », « utilise Opus 4.8 », « utilise Fable pour les tâches de fond », « mets l'effort au maximum », « quel modèle utilises-tu ? ».

## L'écran

« Claudia, où est-ce que je change la police ? » : elle regarde, répond, et entoure le bouton. Cercles, cadres, flèches, surlignage et étiquettes se posent par-dessus les fenêtres sans gêner les clics. Ils s'effacent seuls au bout de quinze secondes, dès que la page dessous change, ou avec « efface les dessins ».

L'image part avec ta phrase quand elle parle de l'écran, sans aller-retour. Sous Wayland, le bureau demande ton accord la première fois et montre son voyant. Claudia arrête de regarder après trois minutes, sauf avec le réglage « Garder l'écran sous les yeux » (ou « surveille mon écran ») : 10 images par seconde au plus, et les 30 dernières secondes en mémoire pour « qu'est-ce qui vient de se passer ? ». Claude ne reçoit une image que si tu poses une question.

## Vie privée

- Le son ne quitte pas le PC et n'est jamais enregistré.
- Le texte de tes demandes, et les fichiers que Claude lit, vont à Anthropic avec ton compte. Aucun autre service, aucune statistique.
- Une image de l'écran part à Anthropic avec tout ce qui est visible, quand ta question porte dessus. Elle n'est pas écrite sur le disque.
- Le dashboard n'écoute que sur `127.0.0.1` et demande une clé locale.
- Tout est dans `~/.local/share/claudia` (Windows : `%LOCALAPPDATA%\Claudia`) : conversation, notes, réglages, mémoire. Conversation, activité et tâches de plus de 60 jours s'effacent.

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
bulle à l'écran ────────────────┘                    └─► rappels, SQLite ◄─► tâches de fond (un programme chacune)
```

| Fichier | Rôle |
|---|---|
| `claudia/coeur.py`, `serveur.py` | relie tout ; serveur local et sa protection |
| `claudia/reflexes.py` | ordres immédiats |
| `claudia/cerveau/` | session Claude, permissions, consignes, outils |
| `claudia/projets.py`, `executions.py` | projets, commandes |
| `claudia/taches.py`, `travail.py` | tâches de fond : suivi par le cœur, et programme séparé de chacune, reliés par la base SQLite |
| `claudia/voix/`, `affichage/` | micro, transcription, voix ; fenêtre du dashboard (WebKitGTK ou WebView2), bulle, dessins, capture de l'écran |
| `claudia/manuel/` | documentation, lue par la page Aide et par Claudia |
| `claudia/regard.py` | ce que Claudia voit, et où elle dessine |
| `claudia/page/` | dashboard, sans étape de construction |
| `paquet/` | construction et essai de l'app Linux et Windows |
| `site/` | page de présentation, statique |

Le cœur, le dashboard et la bulle n'utilisent que la bibliothèque standard de Python.

## Tester

```bash
./scripts/essais.sh --navigateur
```

Les tests remplacent Claude par un programme qui parle le même protocole : ils ne consomment rien. `python scripts/captures.py` refait les images de la présentation.

## Contribuer

[CONTRIBUTING.md](CONTRIBUTING.md) explique la mise en place, les branches et les règles. Les pull requests visent `dev` ; chaque fusion de `dev` dans `main` publie une version. Une faille se signale [en privé](SECURITY.md).

## Limites connues

- Voir l'écran sous Linux demande `python3-gi` et `gstreamer1.0-pipewire`, présents d'origine avec Ubuntu. Un seul écran à la fois, celui choisi au partage. Sans gestionnaire de composition (vieux X11), les dessins auraient un fond noir.
- Sous Windows : l'écran principal seulement, et sans mémoire des 30 dernières secondes.
- Whisper se trompe parfois sur les mots anglais. Ajoute les tiens dans Réglages, Mots à reconnaître.
- Windows est couvert par les tests automatiques, installation comprise, pas encore par un essai à la voix.

## Licence

GPL-3.0. Projet indépendant : Claude et Claude Code sont des produits d'Anthropic, qui n'est pas lié à ce projet.

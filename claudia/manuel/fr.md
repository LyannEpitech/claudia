# premiers | Premiers pas

Claudia est une assistante pour ton ordinateur, orientée code. Tu lui parles ou tu lui écris ; elle travaille dans tes projets et te répond à voix haute. Le raisonnement passe par Claude Code, avec ton propre compte Claude.

## Ce qu'il faut
Claude Code | le programme d'Anthropic, et un abonnement Claude payant : l'offre gratuite n'y donne pas accès. Sans lui, seuls les ordres immédiats marchent.
Git | pour voir l'état de tes projets.
Un micro | facultatif : tout marche aussi à l'écrit.

## L'assistant d'installation
Au premier lancement, s'il manque quelque chose, l'assistant s'ouvre. Pour le revoir : « ouvre l'assistant d'installation », ou Réglages, « Contrôle ».
1. Décoche ce que tu ne veux pas, puis clique sur « Installer ». Le bouton donne la taille totale : Claude Code environ 330 Mo, la voix 63 Mo, la transcription 465 Mo. Tu peux quitter la page, l'installation continue.
2. Clique sur « Se connecter ». Un terminal s'ouvre avec le programme d'Anthropic, puis ton navigateur : tu te connectes directement auprès d'Anthropic. Claudia ne voit ni ton mot de passe, ni ton code, ni ta clé de connexion ; elle demande seulement à Claude Code s'il est connecté.
3. Clique sur « Commencer ».
Claude Code s'installe avec l'installateur officiel, dans ton dossier personnel. Git passe par le système, qui peut demander ton mot de passe dans sa propre fenêtre. Dans un terminal, `claudia installer` fait la même chose.
Tu peux aussi le demander à Claudia par écrit : « télécharge ce qui manque ». Elle attend ton accord avant chaque téléchargement.

## Première demande
1. Choisis un projet dans la liste en haut à droite, ou dis « passe sur le projet boutique ».
2. Écris ou dis « lance les tests », « explique-moi ce projet » ou « qu'est-ce qui a changé ? ».
3. Si Claudia demande un accord, réponds « oui » ou « non », ou clique.

## Exemples de demandes
Code | « corrige le test qui échoue », « ajoute une page de contact », « relis mes modifications »
Travail long | « fais-le en arrière-plan : écris les tests du module de paiement »
Écran | « où est-ce que je clique ? », « qu'est-ce que cette erreur ? »
Quotidien | « rappelle-moi dans dix minutes de sortir le pain », « prends note : appeler Élodie », « ouvre le navigateur »
Elle-même | « parle plus vite », « passe sur Opus », « où en est la tâche ? », « comment je coupe le micro ? »

# dashboard | Le dashboard, page par page

`claudia ouvrir`, ou l'icône Claudia du menu des applications, ouvre la fenêtre de Claudia ; s'il y en a déjà une, elle revient devant. F5 recharge, Ctrl et + ou − changent la taille du texte. Les liens extérieurs s'ouvrent dans ton navigateur. Si le moteur web du système manque (WebKitGTK 4.1 sous Linux, WebView2 sous Windows), un navigateur prend le relais. En haut à droite, sur toutes les pages : le projet actif et le mode de permission. Quand Claudia voit l'écran, un bouton « Voit l'écran » apparaît aussi : un clic l'arrête.

## Accueil
La conversation. En bas, la zone de message : Entrée envoie, Maj+Entrée va à la ligne. On peut coller ou déposer jusqu'à quatre images. Le bouton du micro commence et finit d'écouter ; si la voix est arrêtée, il la démarre. Les demandes d'accord apparaissent ici. « Arrêter » coupe la réponse en cours. À droite : la fiche affichée par Claudia, ce qui tourne et les prochains rappels.

## Projets
À gauche, tes projets, avec un filtre. À droite, le projet choisi : « Travailler dessus » le rend actif ; « Ouvrir l'éditeur » et « Ouvrir le dossier » ; les commandes connues, à lancer d'un clic avec leur sortie en direct ; l'état Git, un clic sur un fichier montre ses modifications ; « Confier une tâche ».

## Tâches
Les tâches de fond : en lancer une, l'arrêter, la reprendre, ouvrir « Détail » pour la consigne entière et chaque action faite, même pendant qu'elle travaille, et « Compte rendu » à la fin.

## Agenda
Les notes et les rappels : ajouter, cocher, supprimer.

## Activité
Tout ce que Claude a lu, lancé ou modifié, avec ce qui a été accepté ou refusé.

## Extensions
Skills, plugins et serveurs MCP : ajouter, mettre en pause, modifier, supprimer.

## Réglages
Permissions, voix, modèles, écran, projets, mémoire, aspect, puis « Contrôle », qui dit ce qui est prêt et ce qui manque.

## Aide
Cette documentation, avec une recherche. Sur un petit écran, on y va par Réglages, carte « Contrôle ».

# voix | Parler et écouter

## Quatre façons de parler
Le bouton | le micro de la page Accueil : un clic pour commencer, un clic pour finir.
La touche | celle à gauche du 1, maintenue pendant que tu parles. Réglable. Sous Wayland, elle ne marche que devant certaines fenêtres : préfère un raccourci.
Un raccourci du bureau | lie une touche à la commande `claudia parler` dans les réglages de ton système : un appui commence, un autre finit.
Le mot « Claudia » | à activer dans Réglages, Voix. Le micro reste alors ouvert : dis « Claudia, lance les tests ». Ce qui ne lui est pas adressé est oublié aussitôt.

## Ordres immédiats
Compris sur place, sans Claude, donc sans délai et sans consommer l'abonnement.
Projet | « lance les tests », « lance le serveur », « arrête le serveur », « passe sur le projet X », « état du projet », « quel projet »
Temps | « quelle heure est-il », « minuteur de 5 minutes », « rappelle-moi dans 10 minutes de… »
Notes | « prends note : … »
Modèle | « passe sur Opus », « passe sur Sonnet pour les tâches de fond », « effort élevé », « quel modèle tu utilises »
Permissions | « mode libre », « mode demander », « mode lecture seule »
Tâches | « arrête la tâche », s'il n'y en a qu'une ; « reprends la tâche »
Écran | « garde un œil sur l'écran », « ne regarde plus l'écran », « efface les dessins »
Extensions | « quelles sont tes skills », « active la skill X », « mets en pause le plugin X »
Parole | « stop », « répète », « coupe le micro »
Fenêtres | « ouvre le dashboard », « ouvre l'aide », « ouvre l'assistant d'installation »
Toute autre phrase part à Claude, y compris les mêmes demandes dites autrement.

## Couper
« Stop » arrête la parole et la réponse en cours ; les tâches de fond et les serveurs continuent. Parler à Claudia pendant qu'elle répond la coupe aussi. « Coupe le micro » désactive le mot « Claudia ». Pour qu'elle se taise mais réponde encore par écrit, désactive « Répondre à voix haute ».

## La bulle
Un petit bandeau en bas de l'écran montre qu'elle écoute, réfléchit, parle ou attend un accord. Les clics passent au travers.

## Mieux être comprise
Ajoute les noms propres et les sigles dans Réglages, Voix, « Mots à reconnaître », puis relance la voix. Les noms de tes projets y sont déjà. Un modèle Whisper plus gros comprend mieux, mais plus lentement.

# projets | Projets et commandes

## Trouver les projets
Claudia cherche dans les dossiers habituels (Documents, Projets, dev, code, src…) jusqu'à trois niveaux. Un projet est un dossier avec Git, `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod` ou l'équivalent. Si le tien manque, ajoute son dossier parent dans Réglages, Projets, « Dossiers où chercher ».

## Projet actif
Les questions portent sur lui, et Claude travaille dans son dossier. Son `CLAUDE.md` ou `AGENTS.md` est lu. Sans projet, la conversation est générale.

## Commandes
Claudia reconnaît les scripts de `package.json`, les tests Python, Cargo, Go et les cibles d'un `Makefile`. Pour en ajouter une : page Projets, « Ajouter ou remplacer une commande », ou demande-le-lui ; à la voix, elle demande toujours ton accord, car cette commande pourra ensuite être lancée sans question. Les noms `tests`, `construire`, `serveur` et `verifier` sont compris quand tu dis « lance les tests » ou « lance le serveur ».

## Sortie et verdict
La sortie s'affiche en direct. À la fin, Claudia donne un verdict : nombre de tests réussis ou en échec, ou code d'erreur. Les 20 dernières commandes restent consultables en entier, et les 400 dernières lignes des plus anciennes. Un serveur lancé ainsi s'arrête avec Claudia.

# taches | Tâches de fond

Une tâche de fond est une session Claude à part, dans son propre programme. Elle travaille pendant que la conversation reste libre, et continue si tu fermes le dashboard, si tu arrêtes Claudia ou si elle se relance.

## Lancer
Dis « fais-le en arrière-plan : … », ou écris la consigne dans la page Tâches ou Projets. Donne l'objectif, les contraintes et ce qui prouve que c'est fini : la tâche ne peut pas te poser de question.

## Limites
Une tâche par projet, trois en même temps. Une tâche ne peut pas en lancer une autre, changer les réglages, ni ajouter une extension. Elle garde le modèle et l'effort choisis pour les tâches au moment où elle démarre.

## Suivre
Demande « où en est la tâche ? » : Claudia lit tout ce qu'elle a fait. Dans la page Tâches, « Détail » montre la consigne entière, chaque action avec son heure et son résultat, et ce qu'elle attend. Si une action demande un accord, la question apparaît dans l'Accueil et la tâche attend dix minutes au plus. Claudia fermée, une notification prévient et la tâche attend ton retour ; les outils propres à Claudia (rappels, notes, commandes du projet) lui manquent jusque-là.

## Fin et arrêt
À la fin, Claudia dit le résultat, et le compte rendu reste dans la page. Une tâche arrêtée laisse les fichiers déjà modifiés tels quels : regarde-les avec Git. Si une tâche se termine quand Claudia est fermée, le résultat est dit au prochain démarrage.

`claudia arreter` laisse les tâches travailler ; `claudia arreter tout` les coupe aussi. Mettre à jour ou retirer l'app installée les coupe.

## Reprendre
Une tâche arrêtée, interrompue (PC éteint, mise à jour) ou en échec garde un bouton « Reprendre » dans la page Tâches. Tu peux aussi dire « reprends la tâche », et ajouter une précision : « reprends la tâche 3, mais sans toucher aux tests ». Elle repart avec sa mémoire, vérifie d'abord où en sont les fichiers, et prend le modèle et l'effort réglés à ce moment-là. Si sa mémoire n'existe plus, elle repart de la consigne et de la liste de ce qu'elle a déjà fait. Une tâche ne reprend jamais seule.

Pour cela, Claude Code garde la session des tâches sur ce PC, dans `~/.claude/projects`, comme tes propres sessions.

# agenda | Notes, rappels et mémoire

Notes | « prends note : … ». Claudia peut les relire, les modifier, les cocher et les supprimer. Elles restent jusqu'à ce que tu les supprimes.
Rappels et minuteurs | « rappelle-moi dans une heure de… », « rappelle-moi demain à 9 heures de… ». Dits à voix haute et affichés, un an à l'avance au plus. Si le PC était éteint ou en veille, le rappel est donné au retour, avec la mention du retard.
Mémoire | « retiens que je préfère pnpm ». Relue à chaque conversation. Dans Réglages, Mémoire, tout se lit et se corrige ; « oublie que… » marche aussi. Un mot de passe ou une clé y est refusé.

## Retrouver
« Qu'est-ce que je t'ai demandé hier sur le paiement ? » : Claudia cherche dans la conversation et dans ses actions des 60 derniers jours.

# permissions | Permissions et accords

## Les trois modes
Libre | elle agit tout de suite, mais demande avant l'irréversible. C'est le mode de départ.
Demander | elle demande avant chaque modification et chaque commande. Les simples lectures passent.
Lecture seule | elle lit et explique, sans rien modifier.
On change de mode en haut à droite, dans les réglages, ou en disant « mode lecture seule ».

## Ce qui compte comme irréversible
Supprimer, pousser sur un dépôt distant, effacer du travail dans Git, publier, installer un logiciel, agir sur GitHub ou sur un serveur, arrêter des programmes, écrire hors du projet, lire un fichier de secrets, utiliser un outil MCP qui envoie, paie, publie ou supprime. Ce réglage s'appelle « Demander avant l'irréversible ». C'est un filet contre une phrase mal comprise, pas une protection absolue : un script lancé par une commande anodine peut faire autre chose. Garde tes projets sous Git.

## Ce qui demande toujours ton accord
Dans tous les modes, dès que la demande passe par Claude : ajouter ou supprimer une extension, passer à un mode plus permissif, retirer le garde-fou, ouvrir le micro en continu, garder l'écran sous les yeux, changer d'éditeur, ajouter une commande de projet, télécharger, effacer la conversation, se relancer. Ainsi, un texte lu dans un fichier ou une page ne peut pas élargir ses pouvoirs.

## Ce que dit la question
Elle dit le risque, puis à quoi sert la commande, d'après Claude. La commande exacte est à l'écran, jamais lue à voix haute. En cas de doute, c'est elle qui compte.

## Répondre
« Oui » ou « non », à la voix ou d'un clic. Sans réponse au bout de dix minutes, c'est non. Après un refus, Claudia n'essaie pas autrement.

## Ce qu'elle ne peut jamais faire
Lire ou modifier directement ses propres fichiers privés : clé locale, réglages, base. Elle se règle uniquement par ses outils, soumis aux règles ci-dessus. Elle montre à l'écran mais ne clique pas à ta place.

# extensions | Extensions : skills, plugins, serveurs MCP

Skill | des consignes que Claudia suit quand le sujet s'y prête.
Plugin | un lot de skills, de commandes et de serveurs.
Serveur MCP | des outils sur un autre service : tickets, base de données, documents…

## Ajouter une skill ou un plugin
1. Page Extensions, « Skill ou plugin ».
2. Colle un lien GitHub, le chemin d'un dossier ou d'une archive `.zip` ou `.skill`, ou choisis dans le catalogue en bas de page.
3. « Regarder ce qu'il contient » : rien n'est encore téléchargé.
4. Coche ce que tu veux, puis « Télécharger et ajouter ». La taille est sur le bouton.
À la voix : « installe le plugin… ».

## Écrire une skill
Page Extensions, « Écrire une skill », ou dis « crée une skill pour relire mes mails ».

## Ajouter un serveur MCP
Colle son adresse, sa commande, un bloc JSON ou la ligne `claude mcp add …`. Si le service demande une connexion, un bouton « Se connecter » ouvre sa page. Une clé se saisit dans la page, jamais dans la conversation : elle reste sur ton PC et n'est plus affichée.

## États d'un serveur
connecté | son nombre d'outils est affiché
connexion à faire | clique sur « Se connecter »
valeur à donner | il manque une clé
en échec | la raison est affichée dessous ; souvent, le programme n'est pas installé

## Sécurité
À l'ajout, les autorisations accordées d'avance, les scripts automatiques, les programmes et les réglages d'un plugin sont retirés. Mais une skill reste un texte que Claude suit, et un serveur MCP local un programme qui tourne avec tes droits : n'ajoute que ce en quoi tu as confiance. Ton Claude Code n'est pas modifié. Un changement compte dès la question suivante.

# ecran | Voir et montrer l'écran

Quand tu parles de ce qui est affiché, une image de l'écran part avec ta question. Claudia peut alors entourer, encadrer, surligner ou pointer d'une flèche ce que tu cherches. Les dessins s'effacent seuls, ou dès que la page change.

## Demander
« Où est-ce que je clique ? », « entoure le bouton », « qu'est-ce que ce message ? », « montre-moi comment activer ça ». Pour effacer : « efface les dessins ».

## Garder l'écran sous les yeux
Dans Réglages, Écran. Les réponses arrivent plus vite et, sous Linux, les 30 dernières secondes restent en mémoire : « qu'est-ce qui vient de se passer ? ». Sinon, Claudia ne regarde que si tu en parles, et arrête après trois minutes.

## Sous Linux
La première fois, le bureau demande quel écran partager. Il faut `python3-gi` et `gstreamer1.0-pipewire`, présents d'origine avec Ubuntu. Un seul écran à la fois.

## Sous Windows
L'écran principal seulement, sans la mémoire des 30 dernières secondes.

# modeles | Modèles et effort

## Choisir
Réglages, Claude. La conversation et les tâches de fond ont chacune leur modèle et leur niveau d'effort. À la voix : « passe sur Opus », « effort élevé ».

## Conseils
Conversation | Sonnet avec un effort court : les réponses arrivent en une seconde environ.
Travail complexe | Opus ou Fable, avec plus d'effort : plus lent, et l'abonnement s'use plus vite.
Tâches de fond | un effort moyen ou élevé, puisque tu n'attends pas.

## Niveaux d'effort
low (court), medium (moyen), high (long), xhigh (très long), max (maximal). Tous les modèles ne les acceptent pas tous ; Claudia prend alors le plus proche en dessous.

## Un modèle manque
La liste vient de ton Claude Code : mets-le à jour. Elle est relue toutes les 30 minutes. `CLAUDIA_CLAUDE` impose un programme Claude Code précis.

# reglages | Tous les réglages

Ils se changent dans la page Réglages, ou en le demandant à Claudia. Voici leur nom exact, leur effet et leurs valeurs.

{reglages}

# vieprivee | Vie privée

La voix | transcrite et calculée sur ton PC. Aucun son n'est enregistré ni envoyé.
Ce qui part à Anthropic | tes questions écrites ou transcrites, les fichiers que Claude lit pour répondre, et l'image de l'écran quand la question porte dessus. Tout passe par ton compte Claude Code.
Les extensions | un serveur MCP reçoit ce que Claude lui envoie.
Le dashboard | n'écoute que sur ton PC (127.0.0.1) et demande une clé locale.
Les journaux | ils ne contiennent rien de ce qui est dit.

## Où sont les données
`~/.local/share/claudia` sous Linux, `%LOCALAPPDATA%\Claudia` sous Windows. Conversation, activité, tâches et commandes de plus de 60 jours s'effacent. Notes, rappels à venir et mémoire restent.

## Effacer
« Efface notre conversation », ou Réglages, Mémoire. Pour tout supprimer : arrête Claudia avec `claudia arreter tout`, puis supprime ce dossier.

# depannage | Dépannage

Premier réflexe : Réglages, « Contrôle », ou demande « qu'est-ce qui ne va pas ? ». Claudia lit son état, ses programmes et ses dernières erreurs.

## Elle ne répond pas
Regarde « Compte Claude » dans le contrôle. S'il manque, ouvre l'assistant d'installation et clique sur « Se connecter », ou lance `claude auth login` dans un terminal. Un message sur une limite vient de ton abonnement : attends, ou choisis un modèle plus léger.

## Elle n'entend pas
1. Vérifie que « Service vocal » est en marche dans Réglages, Voix.
2. Choisis le bon micro au même endroit.
3. Vérifie que le modèle de transcription est prêt dans le contrôle.
4. Si la touche ne fait rien sous Wayland, lie `claudia parler` à un raccourci du bureau.

## Elle ne parle pas
Vérifie « Répondre à voix haute », le service vocal, et le fichier de voix dans le contrôle. Sans lui, une voix de secours plus robotique prend le relais.

## Un projet n'apparaît pas
Ajoute son dossier parent dans Réglages, Projets.

## Elle ne voit pas l'écran, ou ne dessine pas
Refais le partage d'écran quand le bureau le demande. Les dessins ont besoin de la bulle : active « Bulle à l'écran ».

## Une page affiche une erreur
Recharge-la avec F5. Si ça continue, dis « relance-toi », ou lance `claudia relancer`. Les tâches de fond en cours continuent.

## Mettre à jour
Télécharge la dernière version sur https://github.com/LyannEpitech/claudia/releases/latest et installe-la par-dessus : réglages, notes et conversation restent. Claudia s'arrête pendant l'installation. Elle ne vérifie pas elle-même s'il existe une nouvelle version.
Les versions instables (`0.1.1-unstable.2`, marquées « Pre-release » sur https://github.com/LyannEpitech/claudia/releases) donnent les nouveautés plus tôt, avec peut-être des erreurs. La version stable suivante s'installe par-dessus.

## Les journaux
`coeur.log`, `voix.log` et `installation.log`, dans le dossier de données.

# technique | Commandes et fonctionnement

## Commandes du terminal
`claudia demarrer` | lance le cœur, la voix et la bulle ; ajoute un nom (`coeur`, `voix`, `bulle`) pour un seul
`claudia arreter` | arrête l'app, ou un seul programme ; les tâches de fond continuent
`claudia arreter tout` | coupe aussi les tâches de fond
`claudia relancer` | arrête puis démarre
`claudia etat` | ce qui tourne
`claudia ouvrir` | ouvre le dashboard ; ajoute une page, comme `claudia ouvrir taches`
`claudia parler` | commence ou finit d'écouter
`claudia demander "…"` | pose une question et affiche la réponse
`claudia dire "…"` | fait parler Claudia
`claudia installer` | télécharge ce qui manque, étape par étape : `dependances`, `voix`, `whisper`
`claudia diagnostic` | ce qui est prêt, ce qui manque
`claudia raccourci` | ajoute Claudia au menu des applications
En anglais : start, stop, restart, status, open, talk, ask, say, install, doctor, shortcut. Depuis le code source sous Windows : `.venv\Scripts\python -m claudia …`.

## Les programmes
Le cœur | relie tout et sert le dashboard sur `127.0.0.1`, port 47910
La voix | micro, transcription Whisper, voix Piper
La bulle | le bandeau et les dessins à l'écran
Claude Code | une session ouverte en permanence, dans le dossier du projet actif

## Ce que Claudia ne fait pas
Elle ne clique pas et ne tape pas dans tes fenêtres, ne tourne pas sur un téléphone ni sous macOS, et ne garde pas de tâche programmée qui se répète. Fermer la fenêtre ne l'arrête pas : c'est `claudia arreter` qui le fait.

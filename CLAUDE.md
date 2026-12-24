# Claudia

Assistante vocale générale, orientée code. Lire `README.md` pour l'architecture.

- Code, commentaires et messages de commit en français. Tout texte montré à la personne passe par `tr(fr, en)` (Python) ou `t(fr, en)` (page).
- Cœur, dashboard et bulle : bibliothèque standard seulement. Pas d'étape de construction pour les pages.
- Jamais de clé API : seul le compte Claude Code de la personne sert (`cerveau/claude.py:environnement`).
- Toute nouvelle action de Claude passe par `cerveau/droits.py`. Claude n'a jamais accès au dossier de données de Claudia.
- Aucun texte extérieur dans `innerHTML`. Le serveur reste sur 127.0.0.1.
- Rien de ce qui est dit n'est écrit dans un journal. Aucun son n'est enregistré.
- Un téléchargement est annoncé avec sa taille et demande un accord.
- Avant de livrer : `./scripts/essais.sh --navigateur`.
- On travaille sur une branche tirée de `dev`. Chaque arrivée sur `dev` publie une version instable, chaque arrivée sur `main` une version stable : seule `dev` y est fusionnée. Voir `CONTRIBUTING.md`.
- Un réglage, une commande, une page ou un bouton nouveau se documente dans `claudia/manuel/fr.md` et `en.md`.

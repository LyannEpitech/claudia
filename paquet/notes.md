**Windows 10 et 11** : `Claudia-Windows-x64.exe`. L'installateur n'est pas signé : Windows peut afficher un avertissement (« Informations complémentaires », puis « Exécuter quand même »).
**Ubuntu, Debian et dérivés** : `Claudia-Linux-x64.deb`, puis `sudo apt install ./Claudia-Linux-x64.deb`.
**Autres Linux** : `Claudia-Linux-x64.tar.gz`, à décompresser, puis `./claudia/claudia ouvrir`.

Au premier lancement, un assistant installe ce qui manque (Claude Code, Git, voix, transcription), avec ton accord, et ouvre la connexion à ton compte. Il faut un abonnement Claude payant. `SHA256SUMS` et `gh attestation verify <fichier> --repo LyannEpitech/claudia` permettent de vérifier les fichiers.

**Windows 10 et 11** : `Claudia-Windows-x64.exe`. L'installateur n'est pas signé : Windows peut afficher un avertissement (« Informations complémentaires », puis « Exécuter quand même »).
**Ubuntu, Debian et dérivés** : `Claudia-Linux-x64.deb`, puis `sudo apt install ./Claudia-Linux-x64.deb`.
**Autres Linux** : `Claudia-Linux-x64.tar.gz`, à décompresser, puis `./claudia/claudia ouvrir`.

Il faut [Claude Code](https://code.claude.com/docs), connecté à ton compte. La voix et la transcription se téléchargent depuis les réglages, avec ton accord. `SHA256SUMS` et `gh attestation verify <fichier> --repo LyannEpitech/claudia` permettent de vérifier les fichiers.

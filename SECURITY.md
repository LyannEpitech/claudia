# Sécurité

Claudia lit et modifie des fichiers et lance des commandes : une faille peut avoir des conséquences réelles.

**N'ouvre pas d'issue publique.** Utilise le [signalement privé de GitHub](https://github.com/LyannEpitech/claudia/security/advisories/new). Décris les étapes, l'effet et la version (`claudia --version`), sans données personnelles. *Reports in English are welcome.*

Seule la dernière version publiée est corrigée.

## Ce qui est une faille

- Une action irréversible, ou qui élargit les pouvoirs de Claude, faite sans l'accord prévu, par exemple à cause d'un texte lu dans un fichier, une page, une skill ou un serveur MCP.
- Une page web ou un autre utilisateur du PC qui atteint le serveur local ou sa clé.
- Du son, des paroles ou des données qui partent ailleurs que ce que le README annonce.
- Une extension qui garde des autorisations censées être retirées à l'ajout.

## Ce qui est une limite connue

La demande avant l'irréversible est un filet, pas un bac à sable. Un script lancé par une commande anodine, ou un serveur MCP que tu as ajouté, tourne avec tes droits.

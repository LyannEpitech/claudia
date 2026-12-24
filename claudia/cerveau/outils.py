"""Outils donnes a Claude (serveur MCP, une ligne JSON par message). Ils ne font rien eux-memes : chaque appel part au coeur."""
import json
import os
import sys

from claudia import client

T, N, E, B = {'type': 'string'}, {'type': 'number'}, {'type': 'integer'}, {'type': 'boolean'}
ZONE = {'type': 'array', 'items': {'type': 'number'}, 'minItems': 4, 'maxItems': 4}
OUTILS = {}


def outil(nom, description, requis=(), /, **champs):
    OUTILS[nom] = {'name': nom, 'description': description, 'inputSchema': {'type': 'object', 'properties': champs, 'required': list(requis), 'additionalProperties': False}}


outil('projets', 'Projets de la personne : nom, dossier, langages, état Git.')
outil('projet_changer', 'Passe la conversation sur un autre projet.', ['nom'], nom=T)
outil('projet_etat', 'État Git détaillé et commandes connues (tests, build, serveur) du projet actif ou d\'un autre.', nom=T)
outil('lancer', "Lance une commande connue du projet : « tests », « construire », « serveur », « verifier », ou un nom exact donné par projet_etat. La sortie s'affiche en direct dans le dashboard. Renvoie le numéro d'exécution.", ['commande'], commande=T, projet=T)
outil('attendre', "Attend la fin d'une exécution et renvoie son verdict et sa sortie.", ['id'], id={'type': 'integer'}, secondes=N)
outil('arreter', 'Arrête une exécution.', ['id'], id={'type': 'integer'})
outil('tache', "Confie un travail long à une session en arrière-plan, sur le projet actif ou un autre. La consigne doit se suffire à elle-même : objectif, fichiers, contraintes, ce qui prouve que c'est fini.", ['consigne'], consigne=T, projet=T)
outil('taches', "Tâches de fond. Sans id : la liste, avec leur état. Avec id : tout le détail, même en cours : consigne, durée, chaque action et son résultat, ce qui attend un accord, compte rendu.", id=E)
outil('tache_arreter', 'Arrête une tâche de fond. Elle pourra reprendre.', ['id'], id=E)
outil('tache_reprendre', "Reprend une tâche arrêtée, interrompue ou en échec là où elle en était, avec sa mémoire. precision : ce que la personne ajoute.", ['id'], id=E, precision=T)
outil('executions', "Dernières commandes lancées, avec leur numéro et leur verdict. « attendre » donne la sortie d'un numéro, même finie.")
outil('commande_projet', "Garde pour un projet une commande que « lancer » connaîtra ensuite ; commande vide : la retire.", ['nom'], nom=T, commande=T, projet=T)
outil('noter', 'Ajoute une note ; avec id, change son texte, la coche (fait) ou la supprime (enlever).', texte=T, id=E, fait=B, enlever=B)
outil('notes', 'Liste les notes et leur numéro.')
outil('rappel', 'Pose un rappel, dit à voix haute le moment venu. Donne dans_minutes, ou a (AAAA-MM-JJ HH:MM, heure locale). Avec id, le déplace, change son texte ou le supprime (enlever).', texte=T, dans_minutes=N, a=T, id=E, enlever=B)
outil('rappels', 'Liste les rappels à venir et leur numéro.')
outil('retenir', 'Garde un fait ou une préférence pour toutes les conversations futures. Jamais un secret. Avec oublier (quelques mots de la ligne), retire un fait gardé.', fait=T, oublier=T)
outil('ouvrir', "Ouvre une adresse web, un dossier, un fichier dans l'éditeur, une application par son nom, ou « editeur » pour le projet.", ['quoi'], quoi=T)
outil('presse_papiers', 'Lit le presse-papiers, ou y copie un texte avec copier.', copier=T)
outil('voir_ecran', "Image de l'écran, maintenant. Seulement si la question porte sur ce qui est affiché. Avec zone, un morceau agrandi, pour lire un petit texte ou viser juste. Avec depuis, les images des dernières secondes (30 au plus), pour « qu'est-ce qui vient de se passer ».",
      vue={'type': 'integer', 'description': "vue dont zone donne les pixels ; sans elle, la dernière"}, zone=ZONE, depuis={'type': 'number', 'description': 'secondes'})
outil('annoter', "Dessine sur l'écran de la personne, par-dessus ses fenêtres, pour lui montrer quelque chose. Les dessins s'effacent seuls, ou dès que la page dessous change. Un nouvel appel remplace les dessins, sauf avec garder.", ['formes'],
      formes={'type': 'array', 'minItems': 1, 'maxItems': 12, 'items': {'type': 'object', 'required': ['forme', 'zone'], 'additionalProperties': False, 'properties': {
          'forme': {'type': 'string', 'enum': ['cercle', 'cadre', 'fleche', 'trait', 'surligne', 'texte'], 'description': 'cercle : entoure. fleche : pointe vers la zone, départ choisi tout seul. trait : de (x1, y1) à (x2, y2). texte : une étiquette seule.'},
          'zone': {**ZONE, 'description': "[x1, y1, x2, y2] : le rectangle exact, au plus juste, de l'élément visé, en pixels de la vue. La marge autour est ajoutée toute seule."},
          'texte': {'type': 'string', 'description': 'étiquette courte, facultative : « 1 », « clique ici »'}, 'couleur': {'type': 'string', 'enum': ['bleu', 'rose', 'jaune', 'vert', 'rouge'], 'description': "bleu, la couleur de Claudia, si elle est omise : le cas normal. rose : un second élément à distinguer. jaune : attention. vert : bon. rouge : erreur. Ou celle que la personne demande."}}}},
      vue={'type': 'integer', 'description': "vue dont viennent les coordonnées ; sans elle, la dernière"}, secondes=N, garder={'type': 'boolean'})
outil('effacer_dessins', "Efface les dessins de l'écran.")
outil('extensions', "Tes extensions : skills, plugins, serveurs MCP. Sans rien, la liste. Avec chercher, le catalogue de plugins. Avec examiner (lien GitHub, dossier, archive ou nom du catalogue), ce que la source contient et son poids.", chercher=T, examiner=T)
outil('extension', "Change tes extensions ; la personne doit accepter. ajouter : source déjà examinée avec « extensions », et elements (noms) s'il y en a plusieurs. ecrire : crée une skill, avec nom, description (quand l'utiliser) et contenu (consignes en Markdown). serveur : ajoute un serveur MCP, avec nom et configuration (adresse, commande ou JSON), jamais une clé. activer, desactiver, enlever : nom.", ['action'],
      action={'type': 'string', 'enum': ['ajouter', 'ecrire', 'serveur', 'activer', 'desactiver', 'enlever']}, nom=T, source=T, elements={'type': 'array', 'items': T, 'maxItems': 100}, description=T, contenu=T, configuration=T)
outil('documentation', "Ta documentation : comment tu fonctionnes, tes pages, tes réglages, tes commandes, tes limites, le dépannage. À lire avant de répondre sur toi. sujet : un chapitre (premiers, dashboard, voix, projets, taches, agenda, permissions, extensions, ecran, modeles, reglages, vieprivee, depannage, technique) ou des mots à chercher.", sujet=T)
outil('etat', "Ton état : version, programmes en marche, ce qui tourne, contrôle de l'installation et dernières erreurs. Pour diagnostiquer une panne.")
outil('reglages', 'Tous tes réglages : valeur actuelle, valeurs possibles, effet ; et les modèles disponibles.')
outil('regler', "Change un de tes réglages, à la demande de la personne. Ce qui te donne plus de pouvoir lui demande son accord.", ['nom', 'valeur'], nom=T, valeur={'description': 'valeur donnée comme possible par « reglages »'})
outil('service', "Démarre, arrête ou relance ta voix ou ta bulle ; « tout » avec relancer te relance entièrement.", ['nom', 'action'], nom={'type': 'string', 'enum': ['voix', 'bulle', 'tout']}, action={'type': 'string', 'enum': ['demarrer', 'arreter', 'relancer']})
outil('installer', 'Télécharge ce qui manque pour parler ou entendre, d\'après « etat ».', ['etape'], etape={'type': 'string', 'enum': ['git', 'dependances', 'voix', 'whisper']})
outil('historique', "Retrouve ce qui s'est dit (conversation) ou ce que tu as fait (actions) ces 60 derniers jours, les plus récents d'abord. chercher : des mots.", quoi={'type': 'string', 'enum': ['conversation', 'actions']}, chercher=T, n=E)
outil('conversation_effacer', 'Efface pour de bon toute la conversation enregistrée.')
outil('montrer', "Ouvre une page du dashboard. precision : numéro d'une tâche (page taches) ou chapitre (page aide). depart : l'assistant d'installation.", ['vue'], precision=T, vue={'type': 'string', 'enum': ['accueil', 'projets', 'taches', 'agenda', 'activite', 'extensions', 'reglages', 'aide', 'depart']})


def appelle(nom, a):
    r = client.demande('/api/outil', {'nom': nom, 'a': a, 'origine': os.environ.get('CLAUDIA_ORIGINE', 'conversation')}, 300)
    if r is None:
        raise OSError("l'application Claudia est fermée, ses outils ne répondent pas. Une tâche de fond continue sans eux, avec les autres outils")
    if 'erreur' in r:
        raise ValueError(r['erreur'])
    return r['r']


def traite(m, appelle=appelle):
    "Reponse a un message, ou None pour une notification."
    n, i = m.get('method'), m.get('id')
    if i is None:
        return None
    if n == 'initialize':
        r = {'protocolVersion': (m.get('params') or {}).get('protocolVersion', '2025-06-18'), 'capabilities': {'tools': {}}, 'serverInfo': {'name': 'claudia', 'version': '1'}}
    elif n == 'ping':
        r = {}
    elif n == 'tools/list':
        r = {'tools': list(OUTILS.values())}
    elif n == 'tools/call':
        q = m.get('params') or {}
        if q.get('name') not in OUTILS:
            return {'jsonrpc': '2.0', 'id': i, 'error': {'code': -32602, 'message': 'outil inconnu'}}
        try:
            x = appelle(q['name'], q.get('arguments') or {})
            r = {'content': x if isinstance(x, list) else [{'type': 'text', 'text': str(x)}]}
        except Exception as e:
            r = {'content': [{'type': 'text', 'text': f'échec : {e}'[:500]}], 'isError': True}
    else:
        return {'jsonrpc': '2.0', 'id': i, 'error': {'code': -32601, 'message': 'méthode inconnue'}}
    return {'jsonrpc': '2.0', 'id': i, 'result': r}


def main():
    from concurrent.futures import ThreadPoolExecutor
    import threading
    verrou, sortie = threading.Lock(), sys.stdout.buffer

    def fait(m):
        r = traite(m)
        if r:
            with verrou:
                sortie.write((json.dumps(r, ensure_ascii=False) + '\n').encode('utf8'))
                sortie.flush()

    with ThreadPoolExecutor(8) as x:
        for ligne in sys.stdin.buffer:
            try:
                m = json.loads(ligne)
            except ValueError:
                continue
            x.submit(fait, m)


if __name__ == '__main__':
    main()

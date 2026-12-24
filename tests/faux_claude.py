"""Remplace Claude Code : meme protocole, reponses fixees par la question."""
import json
import sys
import time


def dit(d):
    print(json.dumps(d), flush=True)


def texte(x):
    for m in x.split(' '):
        dit({'type': 'stream_event', 'event': {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': m + ' '}}})
    dit({'type': 'stream_event', 'event': {'type': 'message_stop'}})


def outil(nom, entree, i='t1'):
    "Demande l'accord ; renvoie la reponse, ou None si on a ete interrompu."
    dit({'type': 'stream_event', 'event': {'type': 'content_block_start', 'content_block': {'type': 'tool_use', 'id': i, 'name': nom}}})
    dit({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': i, 'name': nom, 'input': entree}]}})
    dit({'type': 'control_request', 'request_id': 'r' + i, 'request': {'subtype': 'can_use_tool', 'tool_name': nom, 'input': entree, 'tool_use_id': i}})
    for l in sys.stdin:
        r = json.loads(l)
        if r['type'] == 'control_response':
            r = r['response']['response']
            dit({'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': i, 'is_error': r['behavior'] != 'allow'}]}})
            return r
        if r['type'] == 'control_request':
            return None


dit({'type': 'system', 'subtype': 'init', 'model': 'faux', 'tools': [], 'mcp_servers': [{'name': 'claudia', 'status': 'connected'}]})
sys.stdin.reconfigure(encoding='utf8')
for ligne in sys.stdin:
    m = json.loads(ligne)
    if m['type'] == 'control_request':
        r = m['request']
        x = {'mcp_status': {'mcpServers': [{'name': 'claudia', 'status': 'connected'}, {'name': 'service', 'status': 'needs-auth'}]},
             'mcp_authenticate': {'authUrl': 'https://exemple.fr/entrer' if r.get('serverName') == 'service' else 'file:///etc/passwd'}}.get(r['subtype'], {})
        dit({'type': 'control_response', 'response': {'subtype': 'success', 'request_id': m['request_id'], 'response': x}})
        continue
    if m['type'] != 'user':
        continue
    q = m['message']['content']
    images = 0
    if isinstance(q, list):
        images, q = sum(b['type'] == 'image' for b in q), q[-1]['text']
    q1, erreur = q.split('\n')[0], False
    if 'coupée en route' in q:
        if '--resume' in sys.argv and 'oublie' in sys.argv:
            sys.exit(1)
        texte(('Reprise avec mémoire. ' if '--resume' in sys.argv else 'Reprise sans mémoire. ') + q.replace('\n', ' / '))
    elif 'sans fin' in q1:
        texte('Je commence.')
        time.sleep(120)
    elif 'supprime' in q1:
        r = outil('Bash', {'command': 'rm -r vieux'})
        texte('Rien.' if r is None else "C'est supprimé." if r['behavior'] == 'allow' else "D'accord, je ne touche à rien.")
    elif 'modifie' in q1:
        r = outil('Edit', {'file_path': 'a.py', 'old_string': 'a', 'new_string': 'b'})
        texte('Modifié.' if r['behavior'] == 'allow' else 'Refusé : ' + r['message'])
    elif 'meurs' in q1:
        sys.exit(3)
    elif 'limite' in q1:
        dit({'type': 'result', 'is_error': True, 'result': 'You have hit your usage limit'})
        continue
    elif 'modele absent' in q1:
        dit({'type': 'result', 'is_error': True, 'result': "There's an issue with the selected model (x). It may not exist or you may not have access to it."})
        continue
    elif 'pense longtemps' in q1:
        time.sleep(1)
        texte('Voilà.')
    elif 'lentement' in q1:
        texte('Je commence.')
        time.sleep(1)
        texte('Je termine.')
    elif 'image' in q1:
        texte(f'Je vois {images} image.')
    elif 'contexte' in q1:
        texte(q.replace('\n', ' / '))
    else:
        texte('Voilà la réponse.\n\n### Détails\ncode | 42')
    dit({'type': 'result', 'is_error': erreur, 'result': ''})

// La page Extensions : skills, plugins et serveurs MCP ajoutes a Claudia.
import { t, h, api, alerte, fait } from './outils.js'

const taille = n => n >= 1e6 ? `${(n / 1e6).toLocaleString(t('fr', 'en'), { maximumFractionDigits: 1 })} ${t('Mo', 'MB')}` : `${Math.max(1, Math.round(n / 1000))} ${t('Ko', 'KB')}`
const action = (a, d = {}) => api('/api/extension', { action: a, ...d })
const champ = (titre, aide, c) => h('label.champ', null, h('b', null, titre), c, aide ? h('span.petit.doux', null, aide) : null)
const GENRES = () => ({ skill: t('Skill', 'Skill'), plugin: t('Plugin', 'Plugin'), serveur: t('Serveur MCP', 'MCP server') })

export function extensions (M, suivi, page, regle) {
  let d = null, etats = { pret: false, L: {} }, essais = 0, minuteur = 0, mode = 'source'
  const ajout = h('div.pile'), listes = h('div.pile', null, h('p.doux', null, t('Chargement…', 'Loading…'))), examen = h('div')
  const ici = () => listes.isConnected
  // Un changement fait ailleurs (a la voix) redessine la liste : ce qui est en cours de saisie reste.
  const editeurs = {}, saisies = {}
  function garde (dessine) { const a = document.activeElement; dessine(); if (a !== document.activeElement && a?.isConnected) a.focus({ preventScroll: true }) }

  // --- ajouter
  function montreExamen (r) {
    const cases = r.elements.map(e => ({ e, c: h('input', { type: 'checkbox', checked: r.elements.length === 1, onchange: total }) }))
    const bouton = h('button.b.fort', { onclick: fait(async () => {
      const noms = (await action('ajouter', { source: r.source, elements: cases.filter(x => x.c.checked).map(x => x.e.chemin) })).noms
      examen.replaceChildren(); alerte(t(`Ajouté : ${noms.join(', ')}.`, `Added: ${noms.join(', ')}.`))
    }) })
    function total () {
      const L = cases.filter(x => x.c.checked), n = L.reduce((s, x) => s + x.e.taille, 0)
      bouton.disabled = !L.length
      bouton.textContent = !L.length ? t('Choisis au moins un élément', 'Choose at least one item') : r.telecharge ? t(`Télécharger et ajouter (${taille(n)})`, `Download and add (${taille(n)})`) : t(`Ajouter (${taille(n)})`, `Add (${taille(n)})`)
    }
    total()
    examen.replaceChildren(h('div.examen.pile', null, h('p', null, r.telecharge ? t('Rien n\'est encore téléchargé. Voici ce que contient ce lien :', 'Nothing is downloaded yet. This link contains:') : t('Voici ce que contient cette source :', 'This source contains:')),
      h('div.defile', null, cases.map(({ e, c }) => h('label.rang', null, c, h('span.corps', null, h('b', null, e.nom), h('span.petit.doux', null, ` ${GENRES()[e.genre]} · ${e.fichiers} ${t(e.fichiers > 1 ? 'fichiers' : 'fichier', e.fichiers > 1 ? 'files' : 'file')} · ${taille(e.taille)}${e.deja ? t(' · déjà là, sera remplacé', ' · already here, will be replaced') : ''}`))))),
      h('p.petit.doux', null, t("N'ajoute que ce qui vient de quelqu'un en qui tu as confiance : ces textes guident Claudia. Les scripts automatiques et les autorisations accordées d'avance sont retirés.", 'Only add what comes from someone you trust: these texts guide Claudia. Automatic scripts and permissions granted in advance are removed.')),
      h('div.ligne', null, bouton, h('button.b', { onclick: () => examen.replaceChildren() }, t('Annuler', 'Cancel')))))
    examen.scrollIntoView({ block: 'nearest' })
  }
  const examine = async source => montreExamen(await action('examiner', { source }))
  const FORMES = {
    source: () => {
      const c = h('input', { type: 'text', placeholder: 'https://github.com/anthropics/skills', onkeydown: e => { if (e.key === 'Enter') b.click() } }), b = h('button.b.fort', { onclick: fait(() => examine(c.value)) }, t('Regarder ce qu\'il contient', 'See what it contains'))
      return [champ(t('Lien GitHub, dossier ou archive', 'GitHub link, folder or archive'), t('Un dépôt ou un de ses sous-dossiers, un dossier de ce PC, un fichier .zip ou .skill.', 'A repository or one of its subfolders, a folder on this PC, a .zip or .skill file.'), c), h('div', null, b)]
    },
    serveur: () => {
      const c = h('textarea.mono', { rows: 4, placeholder: 'https://mcp.exemple.com/mcp\nnpx -y @exemple/serveur-mcp\n{ "mcpServers": { … } }' }), n = h('input', { type: 'text', placeholder: t('trouvé tout seul', 'found automatically') }), p = h('textarea.mono', { rows: 2, placeholder: 'API_KEY=…', autocomplete: 'off', spellcheck: false })
      return [champ(t('Adresse, commande ou bloc JSON', 'Address, command or JSON block'), t('Colle ce que donne la documentation du serveur, y compris « claude mcp add … ». Une commande npx ou uvx télécharge le programme à son premier lancement, et ce programme tourne sur ce PC avec tes droits.', 'Paste what the server documentation gives, including "claude mcp add …". An npx or uvx command downloads the program on first launch, and that program runs on this PC with your rights.'), c),
        champ(t('Clés, si le serveur en demande', 'Keys, if the server needs some'), t('Une par ligne : NOM=valeur, ou un en-tête « Authorization: Bearer … ». Elles restent sur ce PC et ne sont plus jamais affichées.', 'One per line: NAME=value, or a header "Authorization: Bearer …". They stay on this PC and are never shown again.'), p), champ(t('Nom', 'Name'), '', n),
        h('div', null, h('button.b.fort', { onclick: fait(async () => { const r = await action('serveur', { configuration: c.value, nom: n.value, prives: p.value }); c.value = n.value = p.value = ''; alerte(t(`Ajouté : ${r.noms.join(', ')}.`, `Added: ${r.noms.join(', ')}.`)) }) }, t('Ajouter le serveur', 'Add the server')))]
    },
    ecrire: () => {
      const n = h('input', { type: 'text', placeholder: t('relire-mes-textes', 'review-my-writing') }), q = h('input', { type: 'text', placeholder: t('Quand je demande de relire un texte ou un mail', 'When I ask to review a text or an email') }), c = h('textarea', { rows: 7, placeholder: t('1. Corrige les fautes.\n2. Garde mon ton.\n3. Dis en une phrase ce que tu as changé.', '1. Fix the mistakes.\n2. Keep my tone.\n3. Say in one sentence what you changed.') })
      return [champ(t('Nom', 'Name'), '', n), champ(t('Quand l\'utiliser', 'When to use it'), t('Claudia lit cette phrase pour savoir si la skill convient.', 'Claudia reads this sentence to know whether the skill fits.'), q), champ(t('Ce qu\'elle doit faire', 'What it must do'), '', c),
        h('div', null, h('button.b.fort', { onclick: fait(async () => { await action('ecrire', { nom: n.value, description: q.value, contenu: c.value }); n.value = q.value = c.value = ''; alerte(t('Skill créée.', 'Skill created.')) }) }, t('Créer la skill', 'Create the skill')))]
    }
  }
  function dessineAjout () {
    const NOMS = { source: t('Skill ou plugin', 'Skill or plugin'), serveur: t('Serveur MCP', 'MCP server'), ecrire: t('Écrire une skill', 'Write a skill') }
    examen.replaceChildren()
    ajout.replaceChildren(h('div.ligne', { role: 'group', 'aria-label': t('Ajouter', 'Add') }, Object.entries(NOMS).map(([k, x]) => h('button.b.onglet', { 'aria-pressed': String(k === mode), onclick: () => { mode = k; dessineAjout() } }, x))), ...FORMES[mode](), examen)
  }

  // --- ce qui est la
  const bascule = (genre, x) => h('input', { type: 'checkbox', checked: x.actif, 'aria-label': t(`Activer ${x.nom}`, `Enable ${x.nom}`), onchange: fait(e => action('activer', { genre, nom: x.nom, actif: e.target.checked })) })
  const supprime = (genre, x) => h('button.b.nu', { 'aria-label': t(`Supprimer ${x.nom}`, `Delete ${x.nom}`), onclick: fait(async () => { if (confirm(t(`Supprimer « ${x.nom} » de Claudia ?`, `Delete "${x.nom}" from Claudia?`))) { await action('enlever', { genre, nom: x.nom }); delete editeurs[x.nom] } }) }, t('Supprimer', 'Delete'))
  const maj = x => x.source ? h('button.b.nu', { onclick: fait(() => examine(x.source)) }, t('Mettre à jour', 'Update')) : null
  const enleve = x => x.enleve?.length ? h('div.petit.doux', null, t('Retiré : ', 'Removed: ') + x.enleve.join(', ') + '.') : null
  const carte = (titre, texte, L, rien) => h('section.carte', null, h('h2', null, titre), texte ? h('p.petit.doux', null, texte) : null, L.length ? L : h('p.doux.petit', null, rien))

  function skill (x) {
    const bloc = editeurs[x.nom] ??= h('div')
    const modifie = fait(async () => {
      if (bloc.firstChild) return bloc.replaceChildren()
      const z = h('textarea.mono', { rows: 14, value: (await api('/api/extensions/texte?nom=' + encodeURIComponent(x.nom))).texte, 'aria-label': 'SKILL.md' })
      bloc.replaceChildren(h('div.pile.examen', null, z, h('div.ligne', null, h('button.b.fort', { onclick: fait(async () => { await action('ecrire', { nom: x.nom, texte: z.value }); bloc.replaceChildren(); alerte(t('Skill enregistrée.', 'Skill saved.')) }) }, t('Enregistrer', 'Save')), h('button.b', { onclick: () => bloc.replaceChildren() }, t('Fermer', 'Close')))))
    })
    return h('div.extension', null, h('div.rang', null, bascule('skill', x), h('div.corps', null, h('b', null, x.nom), h('div.petit.doux.deuxl', { title: x.desc }, x.desc), enleve(x)), h('div.gestes', null, h('button.b.nu', { onclick: modifie }, t('Modifier', 'Edit')), maj(x), supprime('skill', x))), bloc)
  }
  const plugin = x => h('div.rang', null, bascule('plugin', x), h('div.corps', null, h('b', null, x.nom), h('div.petit.doux.deuxl', { title: x.desc }, x.desc), x.contenu?.length ? h('details.petit', null, h('summary', null, x.contenu.length === 1 ? t('1 skill ou commande', '1 skill or command') : t(`${x.contenu.length} skills et commandes`, `${x.contenu.length} skills and commands`)), h('p.doux', null, x.contenu.join(', '))) : null, enleve(x)), h('div.gestes', null, maj(x), supprime('plugin', x)))
  function serveur (x) {
    const e = etats.L[x.nom], S = { connected: ['bon', e?.outils.length === 1 ? t('1 outil', '1 tool') : t(`${e?.outils.length} outils`, `${e?.outils.length} tools`)], pending: ['cours', t('se lance…', 'starting…')], 'needs-auth': ['garde', t('connexion à faire', 'sign-in needed')], failed: ['mal', t('en échec', 'failed')], disabled: ['nul', t('arrêté', 'off')] }
    const [c, m] = !x.actif ? ['nul', t('en pause', 'paused')] : x.manque.length ? ['garde', t('valeur à donner', 'value needed')] : S[e?.etat] ?? ['cours', t('se prépare…', 'getting ready…')]
    const V = Object.fromEntries(x.manque.map(n => [n, saisies[n] ??= h('input', { type: 'password', autocomplete: 'off' })]))
    return h('div.extension', null, h('div.rang', null, x.plugin || x.perso ? null : bascule('serveur', x), h('div.corps', null, h('b', null, x.nom), h('div.petit.doux.mono', null, x.ou), x.plugin ? h('div.petit.doux', null, t(`Vient du plugin ${x.plugin}.`, `Comes from the plugin ${x.plugin}.`)) : null, x.prives?.length ? h('div.petit.doux', null, t('Valeurs gardées : ', 'Stored values: ') + x.prives.join(', ')) : null, x.actif && e?.erreur ? h('div.petit.mal', null, e.erreur) : null,
      x.actif && e?.outils.length ? h('details.petit', null, h('summary', null, t('Voir les outils', 'See the tools')), h('p.doux', null, e.outils.join(', '))) : null),
    h('span.etat.' + c, null, m), h('div.gestes', null, x.actif && e?.etat === 'needs-auth' ? h('button.b.fort', { onclick: fait(async () => { await action('connecter', { nom: x.nom }); essais = 0; suit(); alerte(t('Termine la connexion dans ton navigateur.', 'Finish signing in in your browser.')) }) }, t('Se connecter', 'Sign in')) : null, x.plugin || x.perso ? null : supprime('serveur', x))),
    x.actif && x.manque.length ? h('div.pile.examen', null, Object.entries(V).map(([n, c]) => champ(n, '', c)), h('div', null, h('button.b.fort', { onclick: fait(async () => { await action('valeurs', { valeurs: Object.fromEntries(Object.entries(V).filter(([, c]) => c.value).map(([n, c]) => [n, c.value])) }); for (const n in V) delete saisies[n] }) }, t('Garder', 'Save')))) : null)
  }
  const zoneServeurs = h('div'), resultats = h('div'), cherche = h('input', { type: 'text', placeholder: t('Chercher : github, tests, design…', 'Search: github, tests, design…'), 'aria-label': t('Chercher un plugin', 'Search a plugin'), oninput: () => { clearTimeout(minuteur); minuteur = setTimeout(() => trouve().catch(alerte), 200) } })
  async function trouve () {
    const L = (await api('/api/extensions/catalogue?q=' + encodeURIComponent(cherche.value))).L
    resultats.replaceChildren(...(L.length ? L.map(e => h('div.rang', null, h('div.corps', null, h('b', null, e.titre), h('div.petit.doux.deuxl', { title: e.desc }, e.desc)), h('button.b', { disabled: e.deja, onclick: fait(async () => { mode = 'source'; dessineAjout(); await examine(e.cle) }) }, e.deja ? t('Ajouté', 'Added') : t('Ajouter', 'Add')))) : [h('p.doux.petit', null, t('Rien à ce nom. Un lien GitHub marche aussi.', 'Nothing by that name. A GitHub link works too.'))]))
  }
  function dessineServeurs () {
    const P = d.perso.map(n => ({ nom: n, actif: M.reglages.mcp.includes(n), manque: [], perso: true, ou: t('dans ton Claude Code', 'in your Claude Code') }))
    zoneServeurs.replaceChildren(carte(t('Serveurs MCP', 'MCP servers'), t('Ils donnent à Claudia des outils sur d\'autres services. Elle demande avant d\'envoyer, publier, payer ou supprimer.', 'They give Claudia tools on other services. She asks before sending, publishing, paying or deleting.'), [...d.serveurs.map(serveur), ...P.map(x => { const r = serveur(x); r.firstChild.prepend(h('input', { type: 'checkbox', checked: x.actif, 'aria-label': t(`Activer ${x.nom}`, `Enable ${x.nom}`), onchange: fait(e => regle('mcp', e.target.checked ? [...M.reglages.mcp, x.nom] : M.reglages.mcp.filter(n => n !== x.nom))) })); return r })], t('Aucun serveur pour l\'instant.', 'No server yet.')))
  }
  function dessineListes () {
    const C = d.claude.map(x => h('div.rang', null, h('div.corps', null, h('b', null, x.nom), h('span.petit.doux', null, ' ' + GENRES()[x.genre]), h('div.petit.doux.deuxl', { title: x.desc }, x.desc)), h('button.b', { onclick: fait(async () => { mode = 'source'; dessineAjout(); await examine(x.source) }) }, t('Ajouter', 'Add'))))
    listes.replaceChildren(carte('Skills', t('Des consignes que Claudia suit quand le sujet s\'y prête.', 'Instructions Claudia follows when the topic calls for it.'), d.skills.map(skill), t('Aucune skill pour l\'instant.', 'No skill yet.')),
      carte('Plugins', t('Des lots de skills, de commandes et de serveurs.', 'Bundles of skills, commands and servers.'), d.plugins.map(plugin), t('Aucun plugin pour l\'instant.', 'No plugin yet.')), zoneServeurs,
      ...(C.length ? [carte(t('Déjà dans ton Claude Code', 'Already in your Claude Code'), t('Claudia en prend une copie ; ton Claude Code ne change pas.', 'Claudia takes a copy; your Claude Code does not change.'), [h('div.defile', null, C)])] : []),
      ...(d.catalogue ? [h('section.carte.pile', null, h('div', null, h('h2', null, t('Catalogue', 'Catalogue')), h('p.petit.doux', null, t(`${d.catalogue} plugins, d'après le catalogue de ton Claude Code. La taille est annoncée avant tout téléchargement.`, `${d.catalogue} plugins, from your Claude Code catalogue. The size is announced before any download.`))), cherche, h('div.defile', null, resultats))] : []))
    dessineServeurs()
  }

  // --- suivi : l'etat des serveurs vient de la conversation ouverte
  async function suit () {
    clearTimeout(suit.m)
    if (!ici() || !d) return
    if (![...d.serveurs, ...M.reglages.mcp].length) return
    try { etats = await api('/api/extensions/etat') } catch { etats = { pret: false, L: {} } }
    if (!ici()) return
    garde(dessineServeurs)
    if (++essais < 80 && (!etats.pret || Object.values(etats.L).some(x => x.etat !== 'connected' && x.etat !== 'failed'))) suit.m = setTimeout(suit, essais < 10 ? 1500 : 4000)
  }
  async function charge () { d = await api('/api/extensions'); if (!ici()) return; garde(dessineListes); if (d.catalogue) await trouve(); essais = 0; suit() }
  suivi.pret = () => charge().catch(alerte)
  suivi.extensions = () => charge().catch(alerte)
  suivi.reglages = () => { if (d) { essais = 0; suit() } }
  dessineAjout()
  return page(t('Extensions', 'Extensions'), t('Ce que tu ajoutes à Claudia sert dès la question suivante. À la voix : « active la skill… », « installe le plugin… », « crée une skill pour… ».', 'What you add to Claudia works from the next question. By voice: "enable the skill…", "install the plugin…", "create a skill for…".'),
    h('div.pile', null, h('section.carte.pile', null, h('h2', null, t('Ajouter', 'Add')), ajout), listes))
}

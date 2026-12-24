import { etat as langue, t, h, icone, api, alerte, fait, nom, heure, jour, quand, duree, rendu, diff, changement, onde } from './outils.js'
import { extensions as pageExtensions } from './extensions.js'
import { depart as pageDepart, manque } from './depart.js'

const $ = s => document.querySelector(s)
const M = { echanges: [], permissions: [], rappels: [], notes: [], executions: new Map(), taches: new Map(), projets: [], etat: {}, reglages: {}, vif: '', outils: [], images: [] }
const VUES = { accueil, projets, taches, agenda, activite, extensions, reglages, aide, depart }
const NOMS = () => ({ accueil: t('Accueil', 'Home'), projets: t('Projets', 'Projects'), taches: t('Tâches', 'Tasks'), agenda: t('Agenda', 'Planner'), activite: t('Activité', 'Activity'), extensions: t('Extensions', 'Extensions'), reglages: t('Réglages', 'Settings'), aide: t('Aide', 'Help') })
const TITRES = () => ({ ...NOMS(), depart: t('Installation', 'Setup') }) // hors du menu
let cible = '' // « taches/12 », « aide/voix » : ce qu'il faut ouvrir dans la page
let vue = '', suivi = {}, choisi = null, brouillon = sessionStorage.getItem('brouillon') ?? ''
sessionStorage.removeItem('brouillon')
const ligneOnde = onde()

const ETATS = () => ({ coupe: t('Micro fermé', 'Microphone off'), demarre: t('La voix se prépare…', 'Voice is starting…'), ecoute: t('Dis « Claudia »', 'Say "Claudia"'), enregistre: t("Je t'écoute", 'Listening'), transcrit: t('Je comprends…', 'Got it…'), reflechit: t('Je travaille…', 'Working…'), parle: t('Je parle', 'Speaking'), attend: t("J'attends ton accord", 'Waiting for your OK') })
const MODES = () => ({ libre: t('Libre', 'Free'), demander: t('Demander', 'Ask first'), lecture: t('Lecture seule', 'Read only') })

// --- cadre
function cadre () {
  document.documentElement.lang = langue.en ? 'en' : 'fr'
  document.documentElement.dataset.theme = M.reglages.theme
  const n = { taches: [...M.taches.values()].filter(x => !x.fin).length, accueil: M.permissions.length }
  $('#nav').replaceChildren(...Object.entries(NOMS()).map(([k, x]) => h('a', { href: '#' + k, 'aria-current': k === vue ? 'page' : null }, icone(k), x, n[k] ? h('span.pastille', null, n[k]) : null)))
  const p = M.etat.projet
  const L = [...M.projets]
  if (p && !L.some(x => x.chemin === p.chemin)) L.unshift(p)
  $('#cadran').replaceChildren(
    ...(M.etat.regard ? [h('button.b.voit', { title: t("Claudia voit ton écran. Clique pour arrêter.", 'Claudia sees your screen. Click to stop.'), onclick: fait(() => api('/api/regard/fermer', {})) }, t("Voit l'écran", 'Sees the screen'))] : []),
    h('select', { 'aria-label': t('Projet actif', 'Active project'), onchange: fait(e => api('/api/projet', { chemin: e.target.value })) }, h('option', { value: '' }, t('Sans projet', 'No project')), L.map(x => h('option', { value: x.chemin, selected: x.chemin === p?.chemin }, x.nom))),
    h('select', { 'aria-label': t('Permissions', 'Permissions'), title: t('Ce que Claudia peut faire sans demander', 'What Claudia may do without asking'), onchange: fait(e => regle('permission', e.target.value)) }, Object.entries(MODES()).map(([k, x]) => h('option', { value: k, selected: k === M.reglages.permission }, x))))
  document.title = (M.permissions.length ? '● ' : '') + `${TITRES()[vue]} · Claudia`
}
let demandes = 0
const regle = async (k, v) => { const n = ++demandes, r = await api('/api/reglages', { [k]: v }); if (n === demandes) { M.reglages = r; cadre(); suivi.reglages?.() } } // une reponse en retard n'efface pas un choix plus recent
function va () {
  const [v, x = ''] = location.hash.slice(1).split('/')
  cible = x
  const nouvelle = VUES[v] ? v : 'accueil'
  if (nouvelle !== vue) { vue = nouvelle; suivi = {}; dessine(); $('#vue').focus({ preventScroll: true }) } else if (x) suivi.cible?.()
}
function dessine () {
  suivi = {}
  cadre()
  $('#vue').replaceChildren(VUES[vue]())
  suivi.pret?.()
}
const page = (titre, texte, ...x) => h('div.page', null, h('div.tete', null, h('h1', null, titre), texte ? h('p', null, texte) : null), ...x)
const vide = x => h('div.vide', null, x)

// --- accueil
function carteEchange (e) {
  const c = h('div.dit.' + e.qui, null, e.qui === 'toi' ? e.texte : [h('time', { dateTime: new Date(e.t * 1000).toISOString() }, heure(e.t)), rendu(e.texte)])
  return c
}
function permission (q) {
  const r = accord => fait(() => api('/api/permission', { id: q.id, accord }))
  return h('section.permission', { 'aria-label': q.phrase }, h('h2', null, q.phrase), q.but ? h('p', null, q.but) : null, h('p.petit', null, [q.dossier, q.origine.startsWith('tache') ? t('tâche de fond', 'background task') : null, q.danger ? t('difficile à annuler', 'hard to undo') : null].filter(Boolean).join(' · ')),
    changement(q.outil, q.detail) ?? h('pre', null, q.resume), h('div.ligne', null, h('button.b.fort', { onclick: r(true) }, t('Accepter', 'Allow')), h('button.b', { onclick: r(false) }, t('Refuser', 'Refuse')), h('span.petit.doux', null, t('ou réponds « oui » ou « non »', 'or answer "yes" or "no"'))))
}
function accueil () {
  const dits = h('div.dits', { tabIndex: 0, 'aria-label': 'Conversation' }), cote = h('aside.cote'), msg = h('span'), arret = h('button.b.nu', { onclick: fait(() => api('/api/stop', {})) }, icone('stop'), t('Arrêter', 'Stop'))
  const zone = h('textarea', { rows: 1, placeholder: t('Demande quelque chose à Claudia', 'Ask Claudia anything'), 'aria-label': t('Message', 'Message'), value: brouillon, oninput: e => { brouillon = e.target.value }, onkeydown: e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); envoie() } }, onpaste: e => { const F = [...e.clipboardData.files]; if (F.length) { e.preventDefault(); ajoute(F) } } })
  const vignettes = h('div.vignettes'), choix = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp,image/gif', multiple: true, hidden: true, onchange: () => { ajoute([...choix.files]); choix.value = '' } })
  const parler = h('button.b.parler', { onclick: fait(() => M.etat.voix ? api('/api/parler', { bascule: true }) : api('/api/service', { nom: 'voix', action: 'demarrer' }).then(() => alerte(t('La voix démarre, quelques secondes…', 'Voice is starting, a few seconds…')))) })
  const saisie = h('div.saisie', { ondragover: e => { e.preventDefault(); saisie.classList.add('depose') }, ondragleave: () => saisie.classList.remove('depose'), ondrop: e => { e.preventDefault(); saisie.classList.remove('depose'); ajoute([...e.dataTransfer.files]) } }, vignettes, zone,
    h('div.ligne', null, choix, h('button.b.nu', { 'aria-label': t('Ajouter une image', 'Add an image'), title: t('Ajouter une image', 'Add an image'), onclick: () => choix.click() }, icone('image')), parler, h('button.b.fort.droite', { onclick: () => envoie(), 'aria-label': t('Envoyer', 'Send') }, icone('envoi'))))
  function montreImages () { vignettes.replaceChildren(...M.images.map((i, k) => h('button', { title: t('Retirer', 'Remove'), 'aria-label': t("Retirer l'image", 'Remove image'), onclick: () => { M.images.splice(k, 1); montreImages() } }, h('img', { src: i.url, alt: '' })))); vignettes.hidden = !M.images.length }
  async function ajoute (F) {
    for (const f of F.filter(f => f.type.startsWith('image/')).slice(0, 4 - M.images.length)) {
      try { M.images.push(await reduit(f)) } catch { alerte(t('Image illisible.', 'Unreadable image.')) }
    }
    montreImages()
  }
  const envoie = async () => {
    const texte = zone.value.trim(), images = M.images
    if (!texte && !images.length) return
    zone.value = brouillon = ''; M.images = []; montreImages()
    try { await api('/api/question', { texte, images: images.map(({ type, b64 }) => ({ type, b64 })) }) } catch (x) { alerte(x); zone.value = brouillon = texte; M.images = images; montreImages() }
  }
  const enBas = () => dits.scrollHeight - dits.scrollTop - dits.clientHeight < 90
  const descend = (b = true) => { if (b) dits.scrollTop = dits.scrollHeight }
  const vif = h('div.dit.claudia', { hidden: true }), outils = h('div.outils', { hidden: true }), demandes = h('div.pile'), panne = h('div.bandeau', { hidden: true })
  let dernierJour = ''
  const separe = e => { const j = jour(e.t); if (j === dernierJour) return []; dernierJour = j; return [h('div.jour', null, j)] }
  const plus = h('button.b.nu', { onclick: fait(async () => { const { L } = await api('/api/echanges?avant=' + M.echanges[0].id); M.echanges.unshift(...L); if (L.length < 60) M.debut = true; const H = dits.scrollHeight; tout(); dits.scrollTop = dits.scrollHeight - H }) }, t('Messages précédents', 'Earlier messages'))
  function tout () {
    dernierJour = ''
    plus.hidden = M.debut || M.echanges.length < 60
    dits.replaceChildren(...(M.echanges.length ? [h('div.jour', null, plus), ...M.echanges.flatMap(e => [...separe(e), carteEchange(e)])] : [bienvenue()]), outils, vif, demandes)
  }
  const bienvenue = () => h('section.accroche', null, h('h1', null, t('Que fait-on ?', 'What are we doing?')), h('p.doux', null, M.etat.projet ? t(`Claudia travaille dans ${M.etat.projet.nom}. Parle-lui ou écris-lui.`, `Claudia is working in ${M.etat.projet.nom}. Talk or type.`) : t('Choisis un projet en haut, ou pose une question.', 'Pick a project above, or just ask.')),
    h('div.exemples', null, (M.etat.projet ? [t('Lance les tests', 'Run the tests'), t('Explique-moi ce projet', 'Explain this project'), t("Qu'est-ce qui a changé depuis le dernier commit ?", 'What changed since the last commit?')] : [t('Quels sont mes projets ?', 'What are my projects?')]).concat(t('Rappelle-moi dans 20 minutes de faire une pause', 'Remind me in 20 minutes to take a break')).map(x => h('button', { onclick: () => { zone.value = brouillon = x; zone.focus() } }, x))))
  suivi = {
    pret () { montreImages(); this.etat(); this.cote(); this.permissions(); this.vif(); descend(); if (matchMedia('(hover: hover)').matches) zone.focus({ preventScroll: true }) },
    projet: () => { if (!M.echanges.length) tout() },
    echange (e) { const b = enBas(); if (M.echanges.length < 2) tout(); else outils.before(...separe(e), carteEchange(e)); descend(b || e.qui === 'toi') },
    vif () { const b = enBas(); vif.hidden = !M.vif; vif.replaceChildren(...rendu(M.vif)); outils.hidden = !M.outils.length; outils.replaceChildren(...M.outils.slice(-6).map(x => h('span', null, x))); descend(b) },
    permissions () { const b = enBas(); demandes.replaceChildren(...M.permissions.map(permission)); descend(b || M.permissions.length) },
    etat () {
      const e = M.etat
      ligneOnde.mets(e.etat); msg.textContent = ETATS()[e.etat] ?? ''; arret.hidden = !e.occupe && e.etat !== 'parle'
      const p = e.etat === 'enregistre'
      parler.replaceChildren(icone('micro'), e.voix ? p ? t('Fini', 'Done') : t('Parler', 'Talk') : t('Démarrer la voix', 'Start voice')); parler.setAttribute('aria-pressed', p); parler.disabled = e.etat === 'demarre'
      const x = { connexion: [true, t('Claude Code n\'est pas connecté à ton compte.', 'Claude Code is not signed in.')], absent: [true, t("Claude Code n'est pas installé.", 'Claude Code is not installed.')], limite: ['', t("La limite d'usage de ton abonnement Claude est atteinte. Les ordres simples marchent encore.", 'Your Claude plan limit is reached. Simple commands still work.')] }[e.connecte === false ? 'connexion' : e.connecte === null && e.panne ? 'absent' : e.panne]
      panne.hidden = !x; if (x) panne.replaceChildren(x[1], x[0] ? h('a.b', { href: '#depart' }, t('Régler ça', 'Fix this')) : '')
    },
    cote () {
      const E = [...M.executions.values()].filter(x => !x.fin || Date.now() / 1000 - x.fin < 900).sort((a, b) => b.t - a.t).slice(0, 5), T = [...M.taches.values()].slice(0, 4)
      cote.replaceChildren(
        h('section', null, h('h2', null, t('En ce moment', 'Right now')), E.length + T.length ? h('ul', null, E.map(e => h('li', null, h('a', { href: '#projets', onclick: () => { choisi = e.chemin } }, h('div', null, `${e.nom} · ${e.projet}`), etatExec(e)))), T.map(x => h('li', null, h('a', { href: '#taches' }, h('div.coupe', null, x.consigne), etatTache(x))))) : h('p.doux.petit', null, t('Rien ne tourne.', 'Nothing is running.'))),
        h('section', null, h('h2', null, t('À venir', 'Coming up')), M.rappels.length ? h('ul', null, M.rappels.slice(0, 4).map(r => h('li', null, h('div', null, r.texte), h('div.petit.doux', null, quand(r.quand))))) : h('p.doux.petit', null, t('Aucun rappel.', 'No reminders.'))),
        M.fiche ? h('section', null, h('h2', null, M.fiche.titre), h('ul', null, M.fiche.lignes.map(([a, b]) => h('li', null, a ? h('div.petit.doux', null, a) : null, b)))) : '')
    }
  }
  tout()
  return h('div.accueil', null, h('section.fil', null, dits, h('div.pied', null, panne, h('div.onde', null, ligneOnde.element, msg, arret), saisie)), cote)
}
async function reduit (f) {
  const b = await createImageBitmap(f), k = Math.min(1, 1568 / Math.max(b.width, b.height)), c = new OffscreenCanvas(Math.round(b.width * k), Math.round(b.height * k))
  c.getContext('2d').drawImage(b, 0, 0, c.width, c.height)
  let x = await c.convertToBlob({ type: 'image/png' })
  if (x.size > 2e6) x = await c.convertToBlob({ type: 'image/jpeg', quality: 0.88 })
  const u = new Uint8Array(await x.arrayBuffer())
  let s = ''
  for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768))
  return { type: x.type, b64: btoa(s), url: URL.createObjectURL(x) }
}

// --- projets
const etatExec = e => !e.fin ? h('span.etat.cours', null, e.adresse ? h('a', { href: e.adresse, target: '_blank', rel: 'noreferrer noopener', onclick: x => x.stopPropagation() }, e.adresse.replace(/^https?:\/\//, '')) : t('en cours', 'running')) : h(`span.etat.${e.code === 0 ? 'bon' : 'mal'}`, null, (e.verdict ?? '').replace(`${e.projet} : `, '').replace(`${e.projet}: `, ''))
function projets () {
  const liste = h('div'), fiche = h('section.fiche'), cadreP = h('div.projets'), filtre = h('input', { type: 'text', placeholder: t('Filtrer', 'Filter'), 'aria-label': t('Filtrer les projets', 'Filter projects'), oninput: () => montre() })
  choisi ??= M.etat.projet?.chemin ?? null
  const resume = g => !g ? t('sans Git', 'no Git') : [g.branche, g.modifies ? t(`${g.modifies} modifié${g.modifies > 1 ? 's' : ''}`, `${g.modifies} changed`) : null, g.avance ? t(`${g.avance} à pousser`, `${g.avance} to push`) : null].filter(Boolean).join(' · ')
  const montre = () => {
    const f = filtre.value.toLowerCase(), L = M.projets.filter(p => p.nom.toLowerCase().includes(f))
    liste.replaceChildren(...L.map(p => h('button.p', { 'aria-current': p.chemin === choisi ? 'true' : null, onclick: () => { choisi = p.chemin; cadreP.classList.add('ouvert'); montre(); detail() } }, h('b', null, p.nom), p.chemin === M.etat.projet?.chemin ? h('span.petit.doux', null, t(' · actif', ' · active')) : null, h('div.petit.doux.coupe', null, resume(p.git)))))
    if (!L.length) liste.replaceChildren(h('p.doux.petit', null, f ? t('Aucun projet de ce nom.', 'No project with that name.') : t('Aucun projet trouvé. Ajoute un dossier dans les réglages.', 'No project found. Add a folder in Settings.')))
  }
  let D = null, visible = null, fichier = null, recu = 0, attente = null
  const sortie = h('pre.console', { tabIndex: 0, 'aria-label': t('Sortie', 'Output') }), zoneSortie = h('div.pile', { hidden: true }), zoneDiff = h('div')
  async function ouvreSortie (id) {
    visible = id; attente = []
    const r = await api('/api/execution?id=' + id)
    if (visible !== id) return
    sortie.textContent = r.lignes.join('\n'); recu = r.de + r.lignes.length
    const L = attente; attente = null; L.forEach(ajoute) // lignes arrivees pendant le chargement
    titreSortie(M.executions.get(id) ?? r); zoneSortie.hidden = false; sortie.scrollTop = sortie.scrollHeight
  }
  function ajoute (d) {
    const neuves = d.lignes.slice(Math.max(0, recu - d.de))
    if (!neuves.length) return
    sortie.append((recu ? '\n' : '') + neuves.join('\n')); recu = d.de + d.lignes.length
    if (sortie.childNodes.length > 400) sortie.textContent = sortie.textContent.split('\n').slice(-3000).join('\n')
  }
  const titreSortie = e => zoneSortie.replaceChildren(h('div.ligne', null, h('h2', null, e.nom), etatExec(e), h('span.petit.doux.mono.coupe', null, e.commande), !e.fin ? h('button.b.mal.droite', { onclick: fait(() => api('/api/arreter', { id: e.id })) }, t('Arrêter', 'Stop')) : e.code && !e.verdict?.match(/arrêté|stopped/) ? h('button.b.droite', { onclick: fait(async () => { await api('/api/question', { texte: t(`« ${e.nom} » a échoué sur ${e.projet} (exécution ${e.id}). Trouve la cause et corrige.`, `"${e.nom}" failed on ${e.projet} (run ${e.id}). Find the cause and fix it.`) }); location.hash = 'accueil' }) }, t('Demander à Claudia de corriger', 'Ask Claudia to fix it')) : h('span.petit.doux.droite', null, e.fin ? duree(e.fin - e.t) : '')), sortie)
  async function detail (silence) {
    if (!choisi) return fiche.replaceChildren(vide(t('Choisis un projet.', 'Pick a project.')))
    const c = choisi
    try { D = await api('/api/projet?chemin=' + encodeURIComponent(c)) } catch (x) { return fiche.replaceChildren(vide(x.message)) }
    if (c !== choisi) return
    const g = D.git, actif = c === M.etat.projet?.chemin
    const tache = h('textarea', { rows: 3, placeholder: t('Une tâche longue à faire en arrière-plan…', 'A long task to run in the background…'), 'aria-label': t('Tâche de fond', 'Background task') })
    const garde = silence ? fiche.querySelector('textarea')?.value : ''
    if (garde) tache.value = garde
    fiche.replaceChildren(h('div.pile', null,
      h('button.b.nu.retour', { onclick: () => cadreP.classList.remove('ouvert') }, '← ', t('Projets', 'Projects')),
      h('div.ligne', null, h('h1', null, D.nom), h('span.doux', null, D.langages.join(', ')), actif ? h('span.etat.cours.droite', null, t('Projet actif', 'Active project')) : h('button.b.fort.droite', { onclick: fait(() => api('/api/projet', { chemin: c })) }, t('Travailler dessus', 'Work on this'))),
      h('p.petit.doux.mono', null, D.chemin),
      h('div.ligne', null, h('button.b', { onclick: fait(() => api('/api/editeur', { chemin: c })) }, t("Ouvrir l'éditeur", 'Open editor')), h('button.b', { onclick: fait(() => api('/api/dossier', { chemin: c })) }, t('Ouvrir le dossier', 'Open folder'))),
      h('section.carte.pile', null, h('h2', null, t('Commandes', 'Commands')), D.commandes.length ? h('div.commandes', null, D.commandes.map(k => h('button.b', { title: Array.isArray(k.commande) ? k.commande.join(' ') : k.commande, onclick: fait(async () => { const e = await api('/api/lancer', { chemin: c, nom: k.nom }); if (!M.executions.has(e.id)) M.executions.set(e.id, e); ouvreSortie(e.id) }) }, k.nom))) : h('p.doux', null, t('Aucune commande reconnue.', 'No known commands.')), ajoutCommande(c, detail), zoneSortie),
      h('section.carte', null, h('h2', null, 'Git'), !g ? h('p.doux', null, t('Ce dossier n\'est pas suivi par Git.', 'This folder is not tracked by Git.')) : [h('p.petit.doux', null, resume(g), g.dernier ? t(`. Dernier commit ${jour(g.dernier.t)} : ${g.dernier.message}`, `. Last commit ${jour(g.dernier.t)}: ${g.dernier.message}`) : ''),
        g.fichiers?.length ? h('ul.fichiers', null, g.fichiers.slice(0, 200).map(([s, f]) => h('li', null, h('button', { onclick: fait(async () => { fichier = fichier === f ? null : f; zoneDiff.replaceChildren(fichier ? diff((await api(`/api/diff?chemin=${encodeURIComponent(c)}&fichier=${encodeURIComponent(f)}`)).diff) : '') }) }, h('span.signe' + (/[A?]/.test(s) ? '.a' : /D/.test(s) ? '.s' : ''), null, /[A?]/.test(s) ? '+' : /D/.test(s) ? '−' : '~'), h('span.mono.coupe', null, f))))) : h('p', null, t('Rien à commiter.', 'Nothing to commit.')), zoneDiff]),
      h('section.carte.pile', null, h('h2', null, t('Confier une tâche', 'Hand over a task')), tache, h('div', null, h('button.b.fort', { onclick: fait(async () => { await api('/api/tache', { chemin: c, consigne: tache.value }); tache.value = ''; location.hash = 'taches' }) }, t('Lancer la tâche', 'Start the task'))))))
    const e = [...M.executions.values()].filter(x => x.chemin === c).sort((a, b) => b.t - a.t)[0]
    if (!silence) { zoneSortie.hidden = true; zoneDiff.replaceChildren(); if (e) ouvreSortie(e.id) }
  }
  suivi = {
    pret () { montre(); if (choisi) cadreP.classList.add('ouvert'); detail(); chargeProjets() },
    projets: montre, projet: () => { montre(); detail(true) },
    execution: e => { if (e.id === visible) titreSortie(e); if (e.fin && e.chemin === choisi) detail(true) },
    sortie (d) {
      if (d.id !== visible) return
      const b = sortie.scrollHeight - sortie.scrollTop - sortie.clientHeight < 60
      if (attente) attente.push(d); else ajoute(d)
      if (b) sortie.scrollTop = sortie.scrollHeight
    }
  }
  cadreP.append(h('aside.liste', null, filtre, liste), fiche)
  return cadreP
}
function ajoutCommande (c, apres) {
  const n = h('input', { type: 'text', placeholder: t('nom', 'name'), 'aria-label': t('Nom de la commande', 'Command name') }), x = h('input', { type: 'text', placeholder: 'npm run …', 'aria-label': t('Commande', 'Command') })
  return h('details', null, h('summary.petit.doux', null, t('Ajouter ou remplacer une commande', 'Add or replace a command')), h('div.ligne', { style: 'margin-top:10px;flex-wrap:nowrap' }, n, x, h('button.b', { onclick: fait(async () => { await api('/api/commande', { chemin: c, nom: n.value, commande: x.value }); apres() }) }, t('Garder', 'Save'))))
}
async function chargeProjets (neuf) {
  if (neuf) await api('/api/projets', {})
  M.projets = (await api('/api/projets')).L
  cadre(); suivi.projets?.()
}

// --- taches
const etatTache = x => h('span.etat.' + ({ 'en cours': 'cours', finie: 'bon', echec: 'mal' }[x.etat] ?? 'nul'), null, x.fin ? { finie: t('finie', 'done'), echec: t('échec', 'failed'), arretee: t('arrêtée', 'stopped'), interrompue: t('interrompue', 'interrupted') }[x.etat] : x.etape || t('en cours', 'running'))
function taches () {
  const L = h('div.pile'), P = h('select', { 'aria-label': t('Projet', 'Project') }), zone = h('textarea', { rows: 3, 'aria-label': t('Tâche', 'Task'), placeholder: t('Exemple : écris les tests du module de paiement et corrige ce qui échoue', 'Example: write tests for the payment module and fix what fails') })
  const ouverts = new Set(), details = new Map()
  // Le detail d'une tache garde son element : une mise a jour de la liste ne le referme pas
  function detail (x) {
    if (details.has(x.id)) return details.get(x.id).e
    const dedans = h('div.pile'), e = h('details', { ontoggle: () => e.open && charge() }, h('summary', null, h('b', null, t('Détail', 'Details'))), dedans)
    let occupe = false, encore = false
    async function charge () {
      if (occupe) { encore = true; return }
      occupe = true
      try {
        const d = await api('/api/tache?id=' + x.id), bas = dedans.querySelector('.defile'), suit = !bas || bas.scrollHeight - bas.scrollTop - bas.clientHeight < 40, y = bas?.scrollTop ?? 0
        const actions = h('div.defile', { tabIndex: 0, 'aria-label': t('Actions', 'Actions') }, d.actions.map(a => h('div.rang', null, h('time.petit.doux', null, heure(a.t)), h('div.corps.petit', null, h('b', null, a.outil.replace('mcp__claudia__', '').replaceAll('_', ' ')), ' ', h('span.mono', null, a.resume)), a.decision === 'refus' ? h('span.etat.garde', null, t('refusé', 'refused')) : a.ok === 0 ? h('span.etat.mal', null, t('échec', 'failed')) : null)))
        dedans.replaceChildren(...[d.consigne.length > 280 ? h('div', null, h('h3', null, t('Consigne', 'Instructions')), h('p.consigne', null, d.consigne)) : null, d.attend.length ? h('p.etat.garde', null, t('Attend ton accord : ', 'Waiting for your OK: ') + d.attend.join(' ')) : null,
          h('div', null, h('h3', null, t(`Actions (${d.actions.length})`, `Actions (${d.actions.length})`)), d.actions.length ? actions : h('p.petit.doux', null, t('Rien encore.', 'Nothing yet.'))), d.dit && !d.fin ? h('div', null, h('h3', null, t('En train de dire', 'Saying now')), h('div.dit.claudia', null, rendu(d.dit))) : null].filter(Boolean))
        actions.scrollTop = suit && !d.fin ? actions.scrollHeight : y
      } catch (z) { dedans.replaceChildren(h('p', null, z.message)) } finally { occupe = false; if (encore) { encore = false; setTimeout(charge, 400) } }
    }
    details.set(x.id, { e, charge })
    return e
  }
  suivi = {
    pret () { this.projets(); this.tache(); chargeProjets(); this.cible() },
    cible () { const x = details.get(Number(cible)); if (x) { x.e.open = true; x.e.closest('article').scrollIntoView({ block: 'start' }) } },
    activite (a) { const x = details.get(Number(a.origine.match(/^tache (\d+)$/)?.[1])); if (x?.e.open) x.charge() },
    projets: () => P.replaceChildren(...M.projets.map(p => h('option', { value: p.chemin, selected: p.chemin === M.etat.projet?.chemin }, p.nom))),
    tache () {
      L.replaceChildren(...[...M.taches.values()].map(x => h('article.carte', null, h('div.ligne', null, etatTache(x), h('span.petit.doux', null, `${nom(x.projet)} · ${quand(x.t)}${x.fin ? ' · ' + duree((x.avant || 0) + x.fin - (x.depart || x.t)) : ''}`), ['arretee', 'interrompue', 'echec'].includes(x.etat) ? h('button.b.droite', { onclick: fait(() => api('/api/tache/reprendre', { id: x.id })) }, t('Reprendre', 'Resume')) : null, x.fin ? null : h('button.b.mal.droite', { onclick: fait(() => api('/api/tache/arreter', { id: x.id })) }, t('Arrêter', 'Stop'))),
        h('p', null, x.consigne.length > 280 ? x.consigne.slice(0, 280) + '…' : x.consigne), detail(x), x.resultat ? h('details', { open: ouverts.has(x.id), ontoggle: e => e.target.open ? ouverts.add(x.id) : ouverts.delete(x.id) }, h('summary', null, h('b', null, t('Compte rendu', 'Report'))), h('div.dit.claudia', null, rendu(x.resultat))) : null)))
      if (!M.taches.size) L.append(vide(t('Aucune tâche. Confie-en une ci-dessus, ou dis « Claudia, fais-le en arrière-plan ».', 'No tasks. Hand one over above, or say "Claudia, do it in the background".')))
    }
  }
  return page(t('Tâches de fond', 'Background tasks'), t('Claude travaille sur un projet pendant que tu fais autre chose. Elle continue même si Claudia est fermée. Une tâche par projet, trois en même temps.', 'Claude works on a project while you do something else. It keeps going even if Claudia is closed. One task per project, three at a time.'),
    h('div.pile', null, h('section.carte.pile', null, zone, h('div.ligne', { style: 'flex-wrap:nowrap' }, P, h('button.b.fort', { onclick: fait(async () => { await api('/api/tache', { chemin: P.value, consigne: zone.value }); zone.value = '' }) }, t('Lancer', 'Start')))), L))
}

// --- notes et rappels
function agenda () {
  const N = h('div'), R = h('div'), note = h('input', { type: 'text', placeholder: t('Nouvelle note', 'New note'), 'aria-label': t('Nouvelle note', 'New note') }), texte = h('input', { type: 'text', placeholder: t('Me rappeler de…', 'Remind me to…'), 'aria-label': t('Rappel', 'Reminder') })
  const d = new Date(Date.now() + 36e5 - new Date().getTimezoneOffset() * 6e4), date = h('input', { type: 'datetime-local', value: d.toISOString().slice(0, 16), 'aria-label': t('Date et heure', 'Date and time') })
  suivi = {
    pret () { this.notes(); this.rappels() },
    notes: () => N.replaceChildren(...(M.notes.length ? M.notes.map(n => h('div.rang' + (n.fait ? '.fait' : ''), null, h('input', { type: 'checkbox', checked: !!n.fait, 'aria-label': n.texte, onchange: fait(e => api('/api/note', { id: n.id, fait: e.target.checked })) }), h('div.corps', null, n.texte, h('div.petit.doux', null, [nom(n.projet), jour(n.t)].filter(Boolean).join(' · '))), h('button.b.nu', { 'aria-label': t('Supprimer', 'Delete'), onclick: fait(() => api('/api/note', { id: n.id, enleve: true })) }, icone('croix')))) : [vide(t('Dis « Claudia, prends note : … »', 'Say "Claudia, take a note: …"'))])),
    rappels: () => R.replaceChildren(...(M.rappels.length ? M.rappels.map(r => h('div.rang', null, h('div.corps', null, r.texte, h('div.petit.doux', null, quand(r.quand))), h('button.b.nu', { 'aria-label': t('Supprimer', 'Delete'), onclick: fait(() => api('/api/rappel', { id: r.id, enleve: true })) }, icone('croix')))) : [vide(t('Dis « Claudia, rappelle-moi dans 10 minutes de… »', 'Say "Claudia, remind me in 10 minutes to…"'))]))
  }
  const envoi = f => e => { e.preventDefault(); fait(f)() }
  return page(t('Notes et rappels', 'Notes and reminders'), '', h('div.deux', null,
    h('section.carte.pile', null, h('h2', null, t('Rappels', 'Reminders')), h('form.pile', { onsubmit: envoi(async () => { await api('/api/rappel', { texte: texte.value, quand: new Date(date.value).getTime() / 1000 }); texte.value = '' }) }, texte, h('div.ligne', { style: 'flex-wrap:nowrap' }, date, h('button.b', null, t('Ajouter', 'Add')))), R),
    h('section.carte.pile', null, h('h2', null, 'Notes'), h('form.ligne', { style: 'flex-wrap:nowrap', onsubmit: envoi(async () => { await api('/api/note', { texte: note.value }); note.value = '' }) }, note, h('button.b', null, t('Ajouter', 'Add'))), N)))
}

// --- activite
function activite () {
  const L = h('section.carte'), plus = h('button.b', { hidden: true, onclick: fait(() => charge(min)) }, t('Plus ancien', 'Older'))
  let min = null
  const DEC = { accord: ['bon', t('accepté par toi', 'allowed by you')], refus: ['mal', t('refusé', 'refused')] }
  const rang = a => h('details.rang', { id: 'a' + a.id, style: 'display:block' }, h('summary.ligne', { style: 'flex-wrap:nowrap' }, h('span.petit.doux', null, heure(a.t)), h('b.petit', null, a.outil.replace('mcp__claudia__', '')), h('span.mono.coupe.petit', null, a.resume), h('span.droite', null, DEC[a.decision] ? h('span.etat.' + DEC[a.decision][0], null, DEC[a.decision][1]) : a.ok === 0 ? h('span.etat.mal', null, t('échec', 'failed')) : '')),
    h('div.pile', { style: 'margin-top:10px' }, h('p.petit.doux', null, `${nom(a.projet)} · ${a.origine} · ${quand(a.t)}`), changement(a.outil, a.detail) ?? h('pre.mono', null, a.resume)))
  async function charge (avant) {
    const r = await api('/api/activite' + (avant ? '?avant=' + avant : ''))
    if (!avant) L.replaceChildren()
    L.append(...r.L.map(rang)); min = r.L.at(-1)?.id; plus.hidden = r.L.length < 100
    if (!L.children.length) L.append(h('p.doux', null, t('Claude n\'a encore utilisé aucun outil.', 'Claude has not used any tool yet.')))
  }
  suivi = { pret: () => charge().catch(alerte), activite (a) { a.detail = typeof a.detail === 'string' ? JSON.parse(a.detail) : a.detail; const x = document.getElementById('a' + a.id); if (x) { const o = x.open, y = rang(a); y.open = o; x.replaceWith(y) } else { if (!L.querySelector('details')) L.replaceChildren(); L.prepend(rang(a)) } } }
  return page(t('Activité', 'Activity'), t("Tout ce que Claude a lu, lancé ou modifié ici, et ce que tu as accepté ou refusé. Les entrées de plus de 60 jours s'effacent.", 'Everything Claude read, ran or changed here, and what you allowed or refused. Entries older than 60 days are erased.'), h('div.pile', null, L, h('div', null, plus)))
}

// --- extensions
function extensions () { return pageExtensions(M, suivi, page, regle) }
function depart () { return pageDepart(M, suivi, page, regle) }

// --- aide : la documentation que Claudia lit elle aussi
function aide () {
  const L = h('div.pile'), cherche = h('input', { type: 'search', placeholder: t('Chercher : micro, tâche, permission…', 'Search: microphone, task, permission…'), 'aria-label': t("Chercher dans l'aide", 'Search the help'), oninput: () => montre() })
  const plat = x => x.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  let C = []
  function montre () {
    const M = plat(cherche.value).split(/\s+/).filter(Boolean)
    let n = 0
    for (const c of C) {
      const oui = M.every(m => c.plat.includes(m))
      c.e.hidden = !oui; n += oui
      c.e.open = oui && (M.length ? true : c.cle === cible)
    }
    rien.hidden = n > 0
  }
  const rien = vide(t('Rien à ce sujet. Pose la question à Claudia sur la page Accueil.', 'Nothing about that. Ask Claudia on the Home page.'))
  suivi = {
    async pret () {
      try { C = (await api('/api/aide')).L.map(c => ({ ...c, plat: plat(c.titre + ' ' + c.texte), e: h('details.carte.chapitre', { id: 'aide-' + c.cle }, h('summary', null, h('h2', null, c.titre)), h('div.dit', null, rendu(c.texte.replaceAll('« ', '«\u00a0').replaceAll(' »', '\u00a0»')))) })) } catch (x) { return alerte(x) }
      L.replaceChildren(...C.map(c => c.e), rien); montre(); suivi.cible?.()
    },
    cible () { const c = C.find(c => c.cle === cible); if (c) { cherche.value = ''; montre(); c.e.scrollIntoView({ block: 'start' }) } }
  }
  return page(t('Aide', 'Help'), t("Claudia lit cette même documentation : tu peux aussi lui poser la question, ou lui demander de le faire à ta place.", 'Claudia reads this same documentation: you can also ask her, or ask her to do it for you.'), h('div.pile', null, cherche, L))
}

// --- reglages
function reglages () {
  const R = M.reglages, g = k => fait(async e => { const i = e.target; await regle(k, i.type === 'checkbox' ? i.checked : i.type === 'range' || i.type === 'number' ? Number(i.value) : i.value) })
  const ligne = (titre, texte, champ, large) => { const id = 'r' + Math.random().toString(36).slice(2); champ.id = id; return h('div.reglage' + (large ? '.large' : ''), null, h('div', null, h('label', { htmlFor: id }, titre), texte ? h('p', null, texte) : null), champ) }
  const coche = (k, a, b) => ligne(a, b, h('input', { type: 'checkbox', checked: R[k], onchange: g(k) }))
  const choix = (k, a, b, o) => ligne(a, b, h('select', { onchange: g(k) }, Object.entries(o).map(([v, x]) => h('option', { value: v, selected: v === R[k] }, x))))
  const texte = (k, a, b, p = '') => ligne(a, b, h('input', { type: 'text', value: R[k], placeholder: p, onchange: g(k) }))
  const EFFORTS = { low: t('Court', 'Low'), medium: t('Moyen', 'Medium'), high: t('Long', 'High'), xhigh: t('Très long', 'Extra high'), max: t('Maximal', 'Max') }, ordre = Object.keys(EFFORTS)
  const POUR = { fable: t('le plus capable', 'most capable'), opus: t('travail complexe', 'complex work'), sonnet: t('équilibré', 'balanced'), haiku: t('le plus rapide', 'fastest') }
  const paires = [['modele', 'effort'], ['modele_taches', 'effort_taches']].map(([m, e]) => ({ m, e, modele: h('select', { onchange: g(m) }), effort: h('select', { onchange: g(e) }) }))
  let catalogue = []
  const remplit = () => {
    for (const x of paires) {
      const v = M.reglages[x.m], voulu = M.reglages[x.e], fiche = catalogue.find(f => f.valeur === v)
      const option = f => h('option', { value: f.valeur, selected: f.valeur === v }, f.valeur === 'default' ? t('Conseillé par Claude', 'Recommended by Claude') + ` : ${f.nom}` : f.nom + (POUR[f.valeur] ? `, ${POUR[f.valeur]}` : ''))
      const anciens = catalogue.filter(f => f.ancien)
      x.modele.replaceChildren(...(fiche ? [] : [option({ valeur: v, nom: v })]), ...catalogue.filter(f => !f.ancien).map(option), ...(anciens.length ? [h('optgroup', { label: t('Versions précédentes', 'Earlier versions') }, anciens.map(option))] : []))
      const L = fiche ? fiche.efforts : ordre, pris = L.filter(n => ordre.indexOf(n) <= ordre.indexOf(voulu)).at(-1)
      x.effort.replaceChildren(...(L.length ? L.map(n => h('option', { value: n, selected: n === pris }, `${EFFORTS[n]} (${n})`)) : [h('option', null, t('Aucun pour ce modèle', 'None for this model'))]))
      x.effort.disabled = !L.length
    }
  }
  remplit()
  const diag = h('div', null, h('p.doux', null, t('Contrôle en cours…', 'Checking…'))), micros = h('select', { onchange: g('micro') }, h('option', { value: R.micro }, R.micro || t('Celui du système', 'System default'))), memoire = h('textarea', { rows: 5, 'aria-label': t('Mémoire', 'Memory') })
  const racines = h('textarea', { rows: 3, onchange: fait(async e => { await regle('racines', e.target.value.split('\n').map(x => x.trim()).filter(Boolean)); await chargeProjets(true) }) })
  const PERM = { libre: [MODES().libre, t('Claudia agit tout de suite.', 'Claudia acts right away.')], demander: [MODES().demander, t('Elle demande avant chaque modification et chaque commande. Les simples lectures passent.', 'She asks before every change and every command. Plain reads go through.')], lecture: [MODES().lecture, t('Elle lit et explique, sans rien modifier.', 'She reads and explains, and changes nothing.')] }
  // Un telechargement : la taille est sur le bouton, le clic est l'accord
  const barre = h('progress', { max: 1, value: 0, 'aria-label': t('Téléchargement', 'Download') })
  const telecharge = x => h('button.b.fort', { onclick: fait(async () => { await api('/api/installer', { etape: x.etape }) }) }, t(`Télécharger (${x.annonce.match(/\((.*?)\)$/)?.[1]})`, `Download (${x.annonce.match(/\((.*?)\)$/)?.[1]})`))
  suivi = {
    memoire: () => { if (document.activeElement !== memoire) api('/api/memoire').then(r => { memoire.value = r.texte }).catch(alerte) },
    installation (d) {
      if (d.etat === 'en cours') { barre.value = d.part; const z = diag.querySelector(`[data-etape="${d.etape}"]`); if (z && !z.contains(barre)) z.replaceChildren(d.part ? barre : h('span.etat.cours', null, t('téléchargement…', 'downloading…'))); if (!d.part) barre.removeAttribute('value') } else { if (d.etat === 'echec') alerte(t('Le téléchargement a échoué : ', 'The download failed: ') + d.detail); suivi.pret() }
    },
    reglages: remplit,
    pret () {
      api('/api/modeles').then(r => { catalogue = r.L; remplit() }).catch(alerte)
      this.memoire()
      api('/api/diagnostic').then(r => {
        diag.replaceChildren(...r.L.map(x => h('div.rang', null, h('span.etat.' + (x.ok ? 'bon' : 'mal'), null, x.ok ? t('prêt', 'ready') : t('manque', 'missing')), h('div.corps', null, x.nom, h('div.petit.doux.mono', null, x.ok ? x.detail : x.annonce ?? x.faire)), !x.ok && x.etape ? h('div', { 'data-etape': x.etape }, telecharge(x)) : null)))
        if (r.installation?.etat === 'en cours') suivi.installation?.(r.installation)
        racines.value = r.racines.join('\n')
        micros.replaceChildren(h('option', { value: '' }, t('Celui du système', 'System default')), ...r.micros.map(m => h('option', { value: m, selected: m === R.micro }, m)))
      }).catch(x => diag.replaceChildren(h('p', null, x.message)))
    }
  }
  return page(t('Réglages', 'Settings'), '', h('div.pile', null,
    h('section.carte.pile', null, h('h2', null, t('Permissions', 'Permissions')), h('fieldset.choix3', { 'aria-label': t('Permissions', 'Permissions') }, Object.entries(PERM).map(([k, [a, b]]) => h('label', null, h('input', { type: 'radio', name: 'permission', value: k, checked: R.permission === k, onchange: g('permission') }), h('b', null, a), h('span.petit.doux', null, b)))),
      coche('garde', t("Demander avant l'irréversible", 'Ask before anything irreversible'), t("En mode libre, Claudia demande quand même avant de supprimer, pousser, publier, installer, écrire hors du projet ou lire un fichier de secrets. C'est un filet contre une phrase mal comprise, pas une protection absolue.", 'In free mode, Claudia still asks before deleting, pushing, publishing, installing, writing outside the project or reading a secrets file. It is a safety net against a misheard sentence, not absolute protection.'))),
    h('section.carte', null, h('h2', null, t('Voix', 'Voice')),
      ligne(t('Service vocal', 'Voice service'), M.etat.voix ? t('En marche.', 'Running.') : t('Arrêté : le micro est fermé et rien n\'est dit.', 'Stopped: the microphone is off and nothing is spoken.'), h('button.b', { onclick: fait(() => api('/api/service', { nom: 'voix', action: M.etat.voix ? 'arreter' : 'demarrer' })) }, M.etat.voix ? t('Arrêter', 'Stop') : t('Démarrer', 'Start'))),
      coche('eveil', t('Réagir au mot « Claudia »', 'React to the word "Claudia"'), t('Le micro reste ouvert. Le son est analysé sur ce PC, jamais envoyé ni enregistré.', 'The microphone stays open. Sound is processed on this PC, never sent or saved.')),
      coche('voix', t('Répondre à voix haute', 'Answer out loud'), ''), ligne(t('Vitesse de la voix', 'Voice speed'), '', h('input', { type: 'range', min: 0.6, max: 1.8, step: 0.1, value: R.vitesse, onchange: g('vitesse') })), ligne(t('Micro', 'Microphone'), '', micros),
      ligne(t('Touche « parler »', '"Talk" key'), t('Code de la touche à maintenir. 0 : celle à gauche du 1. Sous Wayland, lie plutôt un raccourci du bureau à « claudia parler ».', 'Key code to hold. 0: the key left of 1. On Wayland, bind a desktop shortcut to "claudia talk" instead.'), h('input', { type: 'number', min: 0, max: 1023, value: R.touche, onchange: g('touche') })),
      texte('vocabulaire', t('Mots à reconnaître', 'Words to recognise'), t('Noms propres, bibliothèques, sigles. Au prochain démarrage de la voix.', 'Names, libraries, acronyms. Applied when voice restarts.'), 'Kubernetes, Zustand, Élodie'), coche('bulle', t("Bulle à l'écran", 'On-screen bubble'), t("Montre ce que dit Claudia par-dessus les autres fenêtres, et ses dessins sur l'écran.", 'Shows what Claudia says above other windows, and her drawings on the screen.'))),
    h('section.carte', null, h('h2', null, 'Claude'), ligne(t('Modèle de conversation', 'Conversation model'), t('Liste donnée par ton Claude Code.', 'List provided by your Claude Code.'), paires[0].modele), ligne(t("Niveau d'effort", 'Effort level'), t("Court : les réponses arrivent vite. Plus haut : Claude réfléchit plus longtemps et consomme davantage ton abonnement.", 'Low: answers come fast. Higher: Claude thinks longer and uses more of your plan.'), paires[0].effort), ligne(t('Modèle des tâches de fond', 'Background task model'), '', paires[1].modele), ligne(t("Effort des tâches de fond", 'Background task effort'), '', paires[1].effort)),
    h('section.carte', null, h('h2', null, t('Écran', 'Screen')), h('p.petit.doux', null, t("Quand tu parles de ce qui est affiché, Claudia envoie une image de l'écran à Claude, puis peut entourer ou pointer la réponse. L'image part chez Anthropic avec tout ce qui est visible, et n'est jamais écrite sur le disque.", 'When you talk about what is displayed, Claudia sends a picture of the screen to Claude, then can circle or point at the answer. The picture goes to Anthropic with everything visible, and is never written to disk.')),
      coche('regard', t("Garder l'écran sous les yeux", 'Keep an eye on the screen'), t("Réponse plus rapide, et les 30 dernières secondes restent en mémoire sur ce PC (« qu'est-ce qui vient de se passer ? »). Sinon, Claudia ne regarde que si tu en parles, et arrête après trois minutes.", 'Faster answers, and the last 30 seconds stay in memory on this PC ("what just happened?"). Otherwise Claudia only looks when you mention the screen, and stops after three minutes.'))),
    h('section.carte', null, h('h2', null, t('Projets', 'Projects')), ligne(t('Dossiers où chercher', 'Folders to search'), t('Un par ligne.', 'One per line.'), racines, true), texte('editeur', t('Éditeur de code', 'Code editor'), t('Vide : le premier trouvé sur ce PC.', 'Empty: the first one found on this PC.'), 'code')),
    h('section.carte', null, h('h2', null, t('Mémoire', 'Memory')), ligne(t('Ce que Claudia retient de toi', 'What Claudia remembers about you'), t('Relu à chaque conversation. Tu peux tout modifier.', 'Read at every conversation. You can edit all of it.'), memoire, true), h('div.ligne', null, h('button.b', { onclick: fait(async () => { await api('/api/memoire', { texte: memoire.value }); alerte(t('Mémoire gardée.', 'Memory saved.')) }) }, t('Garder', 'Save')),
      h('button.b.mal.droite', { onclick: fait(async () => { if (confirm(t('Effacer toute la conversation ? Impossible à annuler.', 'Erase the whole conversation? This cannot be undone.'))) { await api('/api/oublier', {}); M.echanges = []; alerte(t('Conversation effacée.', 'Conversation erased.')) } }) }, t('Effacer la conversation', 'Erase the conversation')))),
    h('section.carte', null, h('h2', null, t('Affichage', 'Display')), choix('langue', t('Langue', 'Language'), '', { '': t('Celle du système', 'System'), fr: 'Français', en: 'English' }), choix('theme', t('Thème', 'Theme'), '', { auto: t('Celui du système', 'System'), clair: t('Clair', 'Light'), sombre: t('Sombre', 'Dark') })),
    h('section.carte', null, h('h2', null, t('Contrôle', 'Health check')), diag, h('p.ligne', null, h('a', { href: '#depart' }, t("Ouvrir l'assistant d'installation", 'Open the setup assistant')), h('a', { href: '#aide' }, t("Ouvrir l'aide", 'Open the help'))), h('p.petit.doux', null, `Claudia ${M.version}`, M.mesures?.mediane ? t(` · première phrase en ${duree(M.mesures.mediane)} (médiane des ${M.mesures.n} dernières réponses)`, ` · first sentence in ${duree(M.mesures.mediane)} (median of the last ${M.mesures.n} answers)`) : ''))))
}

// --- evenements du coeur
const RECUS = {
  etat (d) {
    const p = M.etat.projet?.chemin, v = M.etat.voix, o = M.etat.occupe, r = M.etat.regard
    M.etat = d
    if (o && !d.occupe) { M.vif = ''; M.outils = []; suivi.vif?.() }
    if (p !== d.projet?.chemin) { cadre(); suivi.projet?.() } else if (r !== d.regard) cadre()
    if (v !== d.voix && vue === 'reglages') dessine()
    suivi.etat?.()
  },
  echange (d) { M.echanges.push(d); if (d.qui === 'claudia') { M.vif = ''; M.outils = []; suivi.vif?.() } suivi.echange?.(d) },
  morceau (d) { M.vif += d.texte; suivi.attente ??= requestAnimationFrame(() => { suivi.attente = null; suivi.vif?.() }) },
  outil (d) { if (M.vif) M.vif += '\n\n'; M.outils.push(d.nom.replace('mcp__claudia__', '').replaceAll('_', ' ')); suivi.vif?.() },
  permission (d) { M.permissions.push(d); cadre(); suivi.permissions?.(); $('#annonces').textContent = d.phrase; if (vue !== 'accueil') location.hash = 'accueil' },
  permission_fin (d) { M.permissions = M.permissions.filter(x => x.id !== d.id); cadre(); suivi.permissions?.() },
  execution (d) { M.executions.set(d.id, d); suivi.execution?.(d); suivi.cote?.() },
  sortie (d) { suivi.sortie?.(d) },
  tache (d) { const neuf = !M.taches.has(d.id); if (neuf) M.taches = new Map([[d.id, d], ...M.taches]); else M.taches.set(d.id, d); if (neuf || d.fin) cadre(); suivi.tache?.(); suivi.cote?.() },
  rappels (d) { M.rappels = d.L; suivi.rappels?.(); suivi.cote?.() },
  notes (d) { M.notes = d.L; suivi.notes?.() },
  activite (d) { suivi.activite?.(d) },
  fiche (d) { M.fiche = d; suivi.cote?.() },
  sonne (d) { alerte(d.texte) },
  montre (d) { window.focus(); if (d.vue) location.hash = d.vue },
  alerte (d) { alerte(d.texte) },
  installation (d) { suivi.installation?.(d) },
  memoire () { suivi.memoire?.() },
  oubli () { M.echanges = []; if (vue === 'accueil') dessine() },
  projets () { chargeProjets().catch(alerte) },
  extensions () { suivi.extensions?.() },
  reglages (d) { const l = M.reglages.langue, r = M.reglages.regard; M.reglages = d; if (l !== d.langue) charge(); else if (r !== d.regard && vue === 'reglages') dessine(); else { cadre(); suivi.reglages?.() } }
}
async function charge () {
  const d = await api('/api/tout')
  if (M.page && M.page !== d.page) { // Claudia a ete mise a jour : cette page a l'ancien code
    sessionStorage.setItem('brouillon', brouillon)
    return location.reload()
  }
  langue.en = d.langue === 'en'
  Object.assign(M, { ...d, executions: new Map(d.executions.map(e => [e.id, e])), taches: new Map(d.taches.map(e => [e.id, e])), vif: '', outils: [], debut: d.echanges.length < 60 })
  dessine()
}
function branche () {
  const f = new EventSource('/api/flux')
  let coupe = false
  for (const [n, g] of Object.entries(RECUS)) f.addEventListener(n, e => g(JSON.parse(e.data)))
  f.onopen = () => { if (coupe) { coupe = false; charge().catch(alerte) } }
  f.onerror = () => { if (!coupe) { coupe = true; alerte(t('Claudia ne répond plus. Je me reconnecte…', 'Claudia stopped answering. Reconnecting…')) } if (f.readyState === 2) setTimeout(branche, 2000) }
}
addEventListener('hashchange', va)
addEventListener('keydown', e => { if (e.key === 'Escape' && M.etat.occupe) api('/api/stop', {}).catch(alerte) })
{ const [v, x = ''] = location.hash.slice(1).split('/'); vue = VUES[v] ? v : 'accueil'; cible = x }
charge().then(() => {
  branche()
  chargeProjets().catch(alerte)
  // Premier lancement : l'assistant s'ouvre s'il manque quelque chose, puis ne revient plus de lui-meme
  if (M.reglages.assistant && vue === 'accueil') api('/api/diagnostic').then(r => { if (!manque(r)) return regle('assistant', false); if (vue === 'accueil' && !brouillon) location.hash = 'depart' }).catch(() => {})
}).catch(alerte)

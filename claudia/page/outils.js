// Petites fonctions partagees. Aucun texte venu de Claude, d'un fichier ou de la personne ne passe par innerHTML.
export const etat = { en: false }
export const t = (fr, en) => etat.en ? en : fr
export const loc = () => etat.en ? 'en-GB' : 'fr-FR'

export function h (quoi, props, ...enfants) {
  const [balise, ...classes] = quoi.split('.')
  const e = document.createElement(balise || 'div')
  if (classes.length) e.className = classes.join(' ')
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v == null || v === false) continue
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v)
    else if (k in e && k !== 'list') e[k] = v
    else e.setAttribute(k, v === true ? '' : v)
  }
  e.append(...enfants.flat(9).filter(x => x != null && x !== false))
  return e
}

const TRACES = {
  accueil: 'M4 5h16v11H9l-5 4z', projets: 'M3 6h6l2 2h10v11H3z', taches: 'M4 6h10M4 12h16M4 18h7M17 16l2 2 3-4', agenda: 'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z', activite: 'M3 12h4l3-7 4 14 3-7h4',
  aide: 'M9 9a3 3 0 1 1 4 2.8c-.7.3-1 .8-1 1.7M12 17.5v.5M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z',
  extensions: 'M9 4h6v5h5v11H4V9h5zM9 9h6',
  reglages: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5v5M9 14.5v5', micro: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3', image: 'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4', stop: 'M7 7h10v10H7z', envoi: 'M12 20V5M6 11l6-6 6 6', croix: 'M6 6l12 12M18 6L6 18'
}
export function icone (n) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path')
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true'); p.setAttribute('d', TRACES[n]); s.append(p)
  return s
}

export async function api (chemin, d) {
  const r = await fetch(chemin, d === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) })
  const x = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(x.erreur ?? t('Claudia ne répond pas.', 'Claudia is not answering.'))
  return x
}
export function alerte (x) {
  const e = h('div', { role: 'alert' }, String(x.message ?? x))
  document.getElementById('alertes').append(e)
  setTimeout(() => e.remove(), 7000)
}
// Action d'un bouton : bloque pendant l'attente, et dit l'erreur
export const fait = f => async ev => {
  const b = ev?.currentTarget
  if (b?.tagName === 'BUTTON') b.disabled = true
  try { return await f(ev) } catch (x) { alerte(x) } finally { if (b?.tagName === 'BUTTON') b.disabled = false }
}

export const nom = p => (p ?? '').split(/[\\/]/).filter(Boolean).pop() ?? ''
export const heure = s => new Date(s * 1000).toLocaleTimeString(loc(), { hour: '2-digit', minute: '2-digit' })
export const jour = s => {
  const d = new Date(s * 1000), n = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
  return Math.abs(n) < 2 ? new Intl.RelativeTimeFormat(loc(), { numeric: 'auto' }).format(-n, 'day') : d.toLocaleDateString(loc(), { weekday: 'long', day: 'numeric', month: 'long' })
}
export const quand = s => `${jour(s)}, ${heure(s)}`
export const duree = s => s < 60 ? `${s < 10 ? (Math.round(s * 10) / 10).toLocaleString(loc()) : Math.round(s)} s` : s < 3600 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`

// --- texte de Claude : titres, listes, « libelle | texte », code
function enligne (x) {
  const R = []
  let i = 0
  for (const m of x.matchAll(/`([^`]+)`|\*\*([^*]+)\*\*|(https?:\/\/[^\s<>)"'»]+[^\s<>)"'».,;:!?])/g)) {
    R.push(x.slice(i, m.index), m[1] ? h('code', null, m[1]) : m[2] ? h('b', null, m[2]) : h('a', { href: m[3], target: '_blank', rel: 'noreferrer noopener' }, m[3]))
    i = m.index + m[0].length
  }
  return [...R, x.slice(i)]
}
export function rendu (texte) {
  const R = []
  let dl, ul, code
  for (const l of (texte ?? '').split('\n')) {
    if (/^\s*```/.test(l)) {
      if (code) { R.push(h('pre', null, code.join('\n'))); code = null } else code = []
      dl = ul = null
      continue
    }
    if (code) { code.push(l); continue }
    const x = l.trim(), titre = x.match(/^#{1,4}\s+(.*)/), paire = !titre && x.match(/^(?:[-*]\s+)?([^|]{1,80}?)\s+\|\s+(.+)$/), puce = !paire && x.match(/^(?:[-*]|\d+\.)\s+(.*)/)
    if (!paire) dl = null
    if (!puce) ul = null
    if (!x || /^\|?[\s:|-]+$/.test(x)) continue
    if (titre) R.push(h('h3', null, enligne(titre[1])))
    else if (paire) { if (!dl) R.push(dl = h('dl')); dl.append(h('dt', null, enligne(paire[1])), h('dd', null, enligne(paire[2]))) } else if (puce) { const g = /^\d/.test(x) ? 'ol' : 'ul'; if (ul?.localName !== g) R.push(ul = h(g)); ul.append(h('li', null, enligne(puce[1]))) } else R.push(h('p', null, enligne(x)))
  }
  if (code) R.push(h('pre', null, code.join('\n')))
  return R
}
export function diff (texte) {
  if (!texte.trim()) return h('p.doux', null, t('Aucune modification.', 'No changes.'))
  return h('div.diff', { tabIndex: 0 }, texte.replace(/\n$/, '').split('\n').filter(l => !/^(index |--- |\+\+\+ |new file|deleted file|old mode|new mode|similarity)/.test(l)).slice(0, 3000).map(l => {
    const f = l.match(/^diff --git a\/(.*) b\//)
    return f ? h('div.nom', null, f[1]) : h(l[0] === '+' ? 'div.plus' : l[0] === '-' ? 'div.moins' : l.startsWith('@@') ? 'div.bloc' : 'div', null, l || ' ')
  }))
}
// Une modification demandee par Claude, sous forme de diff
export function changement (outil, d) {
  if (!d) return null
  if (d.command) return h('pre.mono', null, d.command)
  const L = (s, x) => (x ?? '').split('\n').map(l => s + l).join('\n')
  if (d.old_string != null) return diff(`${L('-', d.old_string)}\n${L('+', d.new_string)}`)
  if (d.content != null) return diff(L('+', d.content))
  const x = Object.entries(d).filter(([, v]) => v !== '' && v != null)
  return x.length ? h('pre.mono', null, x.map(([k, v]) => `${k} : ${typeof v === 'string' ? v : JSON.stringify(v)}`).join('\n')) : null
}

// --- la ligne d'onde : plate au repos, vivante quand Claudia ecoute, reflechit ou parle
export function onde () {
  const c = h('canvas', { 'aria-hidden': 'true' }), g = c.getContext('2d'), calme = matchMedia('(prefers-reduced-motion: reduce)')
  let mode = 'coupe', force = 0, anime = 0
  const FORCE = { parle: 1, enregistre: 0.85, transcrit: 0.35, reflechit: 0.3, attend: 0.12, demarre: 0.12, ecoute: 0.06 }
  const COULEUR = { enregistre: '--voix', transcrit: '--voix', attend: '--garde', coupe: '--trait' }
  function dessine (ms) {
    anime = 0
    if (!c.isConnected) return
    const l = c.clientWidth, H = c.clientHeight, e = devicePixelRatio || 1, but = FORCE[mode] ?? 0, T = ms / 1000
    if (c.width !== Math.round(l * e)) { c.width = Math.round(l * e); c.height = Math.round(H * e) }
    force += (but - force) * 0.12
    g.setTransform(e, 0, 0, e, 0, 0)
    g.clearRect(0, 0, l, H)
    g.strokeStyle = couleur()
    g.lineWidth = 2.4; g.lineCap = g.lineJoin = 'round'
    g.beginPath()
    for (let x = 0; x <= l; x += 3) {
      const u = x / l, env = Math.sin(Math.PI * u) ** 2
      const y = Math.sin(u * 34 - T * 7) * 0.55 + Math.sin(u * 61 + T * 9) * 0.3 + Math.sin(u * 13 - T * 3) * 0.4
      g.lineTo(x, H / 2 + y * env * force * H * 0.42)
    }
    g.stroke()
    if (!calme.matches && (but || force > 0.01)) relance()
  }
  function couleur () { c.style.color = `var(${COULEUR[mode] ?? '--cobalt'})`; return getComputedStyle(c).color }
  const relance = () => { anime ||= requestAnimationFrame(dessine) }
  new ResizeObserver(relance).observe(c)
  return { element: c, mets (m) { mode = m; if (calme.matches) force = FORCE[m] ?? 0; relance() } }
}

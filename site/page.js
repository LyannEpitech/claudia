const $ = s => document.querySelector(s), calme = matchMedia('(prefers-reduced-motion: reduce)')
const el = (balise, classe, ...x) => { const e = document.createElement(balise); if (classe) e.className = classe; e.append(...x); return e }

// --- la demonstration : [qui, texte, pause avant en ms]
const SCENES = {
  'Corriger un test': [['toi', 'Claudia, lance les tests.', 300], ['fait', 'python3 -m unittest discover\nFAILED (failures=1)', 900], ['elle', 'Boutique : 1 test en échec sur 2.', 500], ['toi', 'Corrige-le.', 1700], ['fait', '− return sum(prix) - remise / 100\n+ return sum(prix) * (1 - remise / 100)', 1900], ['elle', "La remise était retirée comme un montant, pas comme un pourcentage. C'est corrigé, les deux tests passent.", 900]],
  'Dire non': [['toi', 'Claudia, pousse la branche.', 300], ['elle', 'Je peux pousser sur le dépôt distant ?', 1600], ['toi', 'Non, attends.', 1500], ['elle', "D'accord. La branche a deux commits prêts, rien n'est parti.", 1500]],
  'Tâche de fond': [['toi', 'Claudia, documente tout le module paiement en arrière-plan.', 300], ['elle', "C'est lancé. Je te préviens à la fin.", 1800], ['toi', "Rappelle-moi dans dix minutes d'appeler Élodie.", 1700], ['elle', 'Je te le rappelle dans 10 minutes.', 700], ['elle', 'Tâche finie sur boutique. Huit fonctions documentées, les tests passent toujours.', 2600]]
}
const QUI = { toi: 'Toi', elle: 'Claudia', fait: 'À l\'écran' }
let voix = 0, couleur = 0, jeu = 0
async function joue (nom) {
  const n = ++jeu, liste = $('#dialogue')
  document.querySelectorAll('.scene .onglets button').forEach(b => b.setAttribute('aria-pressed', b.textContent === nom))
  liste.replaceChildren()
  for (const [qui, texte, pause] of SCENES[nom]) {
    if (!calme.matches) await new Promise(r => setTimeout(r, pause))
    if (n !== jeu) return
    liste.append(el('li', qui, el('b', '', QUI[qui]), el('span', '', texte)))
    voix = qui === 'fait' ? 0.25 : 1; couleur = qui === 'toi' ? 1 : 0
    const fin = Math.min(2600, 500 + texte.length * 38)
    setTimeout(() => { if (n === jeu && liste.lastChild?.lastChild.textContent === texte) voix = 0.16 }, fin)
    if (!calme.matches && qui !== 'fait') await new Promise(r => setTimeout(r, fin * 0.6))
  }
}
$('.scene .onglets').append(...Object.keys(SCENES).map(n => { const b = el('button', '', n); b.type = 'button'; b.onclick = () => joue(n); return b }))
new IntersectionObserver((L, o) => { if (L[0].isIntersecting) { o.disconnect(); joue(Object.keys(SCENES)[0]) } }, { threshold: 0.2 }).observe($('.scene'))

// --- la ligne d'onde
const c = $('#onde'), g = c.getContext('2d')
let force = 0.16, teinte = 0, visible = true, anime = 0
function dessine (ms) {
  anime = 0
  const e = Math.min(devicePixelRatio || 1, 2), l = c.clientWidth, H = c.clientHeight, T = ms / 1000
  if (c.width !== Math.round(l * e) || c.height !== Math.round(H * e)) { c.width = Math.round(l * e); c.height = Math.round(H * e) }
  force += (voix - force) * 0.06; teinte += (couleur - teinte) * 0.08
  g.setTransform(e, 0, 0, e, 0, 0); g.clearRect(0, 0, l, H)
  const m = (a, b) => Math.round(a + (b - a) * teinte)
  g.strokeStyle = `rgb(${m(110, 255)} ${m(124, 93)} ${m(255, 143)})`; g.lineWidth = 3; g.lineJoin = 'round'
  g.beginPath()
  const k = l / 1200
  for (let x = 0; x <= l; x += 3) {
    const u = x / l, y = Math.sin(u * 46 * k - T * 6) * 0.5 + Math.sin(u * 83 * k + T * 8) * 0.28 + Math.sin(u * 17 * k - T * 2.4) * 0.4
    g.lineTo(x, H / 2 + y * Math.sin(Math.PI * u) ** 1.5 * force * H * 0.4)
  }
  g.stroke()
  if (visible && !calme.matches) relance()
}
const relance = () => { anime ||= requestAnimationFrame(dessine) }
new IntersectionObserver(L => { visible = L[0].isIntersecting; relance() }).observe(c)
new ResizeObserver(relance).observe(c)

// --- les trois modes
const COMMANDE = 'rm journaux/2025-*.log'
const REPONSES = {
  libre: ['demande', 'Je peux supprimer des fichiers ?', "Supprimer ne s'annule pas : elle demande, même en mode libre. Pour modifier du code, elle n'aurait pas demandé."],
  demander: ['demande', 'Je peux supprimer des fichiers ?', 'Elle demande ici, et aussi avant chaque modification de fichier.'],
  lecture: ['', "Je ne peux rien supprimer en lecture seule. Douze journaux de 2025 pourraient partir, je te les affiche.", 'Rien ne change sur ton disque.']
}
function mode (m) {
  const [classe, dit, note] = REPONSES[m]
  $('#reponse').className = 'carte ' + classe
  $('#reponse').replaceChildren(el('strong', '', dit), ...(classe ? [el('pre', '', COMMANDE)] : []), el('span', '', note))
}
document.querySelectorAll('[name=mode]').forEach(i => { i.onchange = () => mode(i.value); if (i.checked) mode(i.value) })

// --- installation
const systeme = s => { document.querySelectorAll('[data-os]').forEach(b => b.setAttribute('aria-pressed', b.dataset.os === s)); document.querySelectorAll('[data-pour]').forEach(p => { p.hidden = p.dataset.pour !== s }) }
document.querySelectorAll('[data-os]').forEach(b => { b.onclick = () => systeme(b.dataset.os) })
if (/Windows/.test(navigator.userAgent)) systeme('windows')
$('#copier').onclick = async () => {
  try { await navigator.clipboard.writeText($('[data-pour]:not([hidden])').textContent); $('#copier').textContent = 'Copié' } catch { $('#copier').textContent = 'Sélectionne le texte' }
  setTimeout(() => { $('#copier').textContent = 'Copier' }, 2000)
}

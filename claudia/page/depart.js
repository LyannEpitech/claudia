// L'assistant du premier lancement : ce qui manque, installe d'un clic. La connexion au compte se fait dans un terminal, avec Claude Code lui-meme.
import { t, h, api, alerte, fait } from './outils.js'

const ROLES = () => ({
  claude: [t('Le moteur de Claudia, par Anthropic. Sans lui, seuls les ordres simples marchent.', "Claudia's engine, by Anthropic. Without it, only simple commands work."), true],
  git: [t("Pour suivre et annuler les changements dans tes projets. Le système peut demander ton mot de passe.", 'To follow and undo changes in your projects. The system may ask for your password.')],
  dependances: [t('Les bibliothèques pour parler et entendre.', 'The libraries for speaking and hearing.')],
  voix: [t('Pour que Claudia te réponde à voix haute.', 'So Claudia can answer out loud.')],
  whisper: [t('Pour te comprendre quand tu parles. Tout reste sur ce PC.', 'To understand you when you speak. Everything stays on this PC.')]
})
const poids = n => t(`${n} Mo`, `${n} MB`)

// Reconnaissance et synthese vocales s'installent ensemble : une seule ligne
const regroupe = L => { const D = L.filter(x => x.etape === 'dependances'); return L.filter(x => x === D[0] || x.etape !== 'dependances').map(x => x === D[0] ? { ...x, nom: t('Parole et écoute', 'Speech and hearing'), ok: D.every(y => y.ok) } : x) }

// Vrai s'il manque quelque chose que l'assistant sait regler
export const manque = r => r.L.some(x => !x.ok && (x.etape || x.compte))

export function depart (M, suivi, page, regle) {
  const choix = new Map(), liste = h('div'), pied = h('div.ligne'), secours = h('div')
  const barre = h('progress', { max: 1, 'aria-label': t('Installation', 'Installation') })
  let L = [], I = null, attend = false, commande = ''
  const ici = () => liste.isConnected
  const enCours = () => I?.etat === 'en cours'
  const charge = async () => { const r = await api('/api/diagnostic'); if (!ici()) return; L = regroupe(r.L); I = r.installation; if (L.find(x => x.compte)?.ok) attend = false; dessine() }
  const quitte = fait(async () => { if (M.reglages.assistant) await regle('assistant', false); location.hash = 'accueil' })
  const connecte = fait(async () => {
    const r = await api('/api/connexion', {})
    attend = true; commande = r.terminal ? '' : r.commande
    dessine()
  })

  function etat (x) {
    if (x.ok) return h('span.etat.bon', null, t('prêt', 'ready'))
    if (enCours() && I.etape === x.etape) { if (I.part) barre.value = I.part; else barre.removeAttribute('value'); return barre }
    if (enCours() && I.reste.includes(x.etape)) return h('span.etat.nul', null, t('en attente', 'waiting'))
    if (I?.rates?.[x.etape]) return h('span.etat.mal', null, t('échec', 'failed'))
    return x.etape ? h('span.petit.doux', null, poids(x.mo)) : null
  }
  function rang (x) {
    const [role, requis] = ROLES()[x.etape] ?? []
    if (x.etape && !choix.has(x.etape)) choix.set(x.etape, true)
    const coche = x.etape && !x.ok && !requis ? h('input', { type: 'checkbox', checked: choix.get(x.etape), disabled: enCours(), 'aria-label': x.nom, onchange: e => { choix.set(x.etape, e.target.checked); bas() } }) : h('span.case' + (x.ok ? '.faite' : ''), { 'aria-hidden': 'true' })
    return h('div.rang', null, coche, h('div.corps', null, h('b', null, x.nom), h('div.petit.doux', null, role), I?.rates?.[x.etape] && !x.ok ? h('div.petit.mono', null, I.rates[x.etape]) : null), etat(x))
  }
  function compte (x) {
    const pret = L.find(y => y.etape === 'claude')?.ok
    return h('div.rang', null, h('span.case' + (x.ok ? '.faite' : ''), { 'aria-hidden': 'true' }), h('div.corps', null, h('b', null, x.nom),
      h('div.petit.doux', null, t("Il faut un abonnement Claude payant (Pro, Max, Team…) : l'offre gratuite ne donne pas accès à Claude Code. Un terminal s'ouvre, et tu te connectes directement auprès d'Anthropic. Claudia ne voit ni ton mot de passe, ni ton code.", 'You need a paid Claude plan (Pro, Max, Team…): the free plan does not include Claude Code. A terminal opens and you sign in directly with Anthropic. Claudia sees neither your password nor your code.')),
      commande && !x.ok ? h('div.petit', null, t('Aucun terminal trouvé. Lance ceci dans le tien : ', 'No terminal found. Run this in yours: '), h('code', null, commande)) : null),
    x.ok ? h('span.etat.bon', null, t('connecté', 'signed in')) : h('div.gestes', null, attend ? h('span.etat.cours', null, t('termine dans le terminal', 'finish in the terminal')) : null, h('button.b' + (pret && !attend ? '.fort' : ''), { disabled: !pret, onclick: connecte }, attend ? t('Rouvrir', 'Open again') : t('Se connecter', 'Sign in'))))
  }
  function bas () {
    const E = L.filter(x => x.etape && !x.ok && choix.get(x.etape)), claude = L.find(x => x.etape === 'claude')?.ok && L.find(x => x.compte)?.ok
    pied.replaceChildren(...[
      E.length || enCours() ? h('button.b.fort', { disabled: enCours(), onclick: fait(async () => { await api('/api/installer', { etapes: E.map(x => x.etape) }); await charge() }) }, enCours() ? t('Installation…', 'Installing…') : t(`Installer (${E.reduce((a, x) => a + x.mo, 0)} Mo)`, `Install (${E.reduce((a, x) => a + x.mo, 0)} MB)`)) : null,
      h('button.b' + (claude && !E.length && !enCours() ? '.fort' : '.nu'), { onclick: quitte }, claude ? t('Commencer', 'Get started') : t('Plus tard', 'Later'))].filter(Boolean))
    secours.replaceChildren(enCours() ? h('p.petit.doux', null, t("Tu peux quitter cette page : l'installation continue.", 'You can leave this page: the installation goes on.')) : '')
  }
  function dessine () {
    const c = L.find(x => x.compte)
    liste.replaceChildren(...L.filter(x => x.etape).flatMap(x => x.etape === 'claude' && c ? [rang(x), compte(c)] : [rang(x)]))
    const m = L.find(x => !x.etape && !x.compte)
    if (m && !m.ok) liste.append(h('div.rang', null, h('span.case'), h('div.corps', null, h('b', null, m.nom), h('div.petit.doux', null, t("Aucun trouvé. Tu peux aussi tout faire à l'écrit.", 'None found. You can also do everything in writing.')))))
    bas()
  }
  suivi.pret = () => charge().catch(alerte)
  suivi.installation = d => { const change = !I || d.etape !== I.etape || d.etat !== I.etat; I = d; if (change) charge().catch(alerte); else if (d.part) barre.value = d.part }
  suivi.etat = () => { if (M.etat.connecte && !L.find(x => x.compte)?.ok) charge().catch(alerte) }
  return page(t('Préparons Claudia', "Let's set up Claudia"), t("Voici ce qu'il lui faut sur ce PC. Décoche ce que tu ne veux pas : tu pourras l'ajouter plus tard.", 'Here is what she needs on this PC. Untick what you do not want: you can add it later.'), h('section.carte', null, liste), h('div.pile.depart', null, pied, secours))
}

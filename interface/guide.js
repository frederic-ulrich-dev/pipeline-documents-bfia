import { processus } from "./processus.js"
import { afficherProcessus } from "./bpmn.js"

const id = nom => document.getElementById(nom)
const guide = id("aide")
const vues = {
  debutant: ["assiste", "simple"],
  moyen: ["assiste", "detail"],
  expert: ["technique", "detail"],
}

function montrerEtape(tache) {
  id("nom-etape").textContent = tache.nom
  for (const champ of ["acteur", "geste", "avant", "apres", "source"]) {
    id(champ).textContent = tache[champ]
  }
  id("source").hidden = !tache.source
  id("etape").showModal()
}

function choisir(groupe, valeur) {
  for (const bouton of id(groupe).querySelectorAll("button")) {
    bouton.setAttribute("aria-pressed", String(bouton.dataset.id === valeur))
  }
}

function afficher() {
  const selection = groupe => id(groupe).querySelector('[aria-pressed="true"]').dataset.id
  const scenario = processus[selection("scenarios")]
  const format = selection("formats")
  const aide = format === "texte" ? "Voici le détail de chaque chemin."
    : "Ouvrez une activité pour suivre les données."
  id("contexte").textContent = scenario.contexte + " " + aide
  id("legende").hidden = format === "texte"
  afficherProcessus(id("schema"), scenario, format, montrerEtape)
}

for (const groupe of ["niveaux", "scenarios", "formats"]) {
  for (const bouton of id(groupe).querySelectorAll("button")) {
    bouton.onclick = () => {
      const valeur = bouton.dataset.id
      choisir(groupe, valeur)
      if (groupe === "niveaux") {
        for (const article of guide.querySelectorAll("[data-lecon]")) {
          article.hidden = article.dataset.lecon !== valeur
        }
        const [scenario, format] = vues[valeur]
        choisir("scenarios", scenario)
        choisir("formats", format)
      }
      afficher()
    }
  }
}

const total = 295435
const montants = { original: 293265, identique: total, centime: total - 1, absent: null }
function francs(centimes) {
  return (centimes / 100).toFixed(2).replace(/\B(?=\d{3}\.)/, " ") + " CHF"
}

function simuler() {
  const qr = montants[id("cas").value]
  id("qr-exemple").textContent = qr === null ? "Absent" : francs(qr)
  const resultat = id("verdict")
  resultat.classList.toggle("accord", qr === total)
  if (qr === null) resultat.textContent = "À vérifier · Montant du QR absent"
  else if (qr === total) resultat.textContent = "OK · Les deux montants concordent"
  else resultat.textContent = "À vérifier · Écart de " + francs(Math.abs(total - qr))
}

function ouvrirGuide() {
  if (guide.open || document.querySelector("dialog[open]")) return
  guide.showModal()
  guide.scrollTop = 0
}

id("cas").onchange = simuler
id("guide").onclick = ouvrirGuide
guide.onclose = () => {
  if (location.hash === "#parcours") history.replaceState(null, "", location.pathname)
  id("guide").focus({ preventScroll: true })
}
function suivreLien() {
  if (location.hash === "#parcours") ouvrirGuide()
}
simuler()
afficher()
suivreLien()
window.addEventListener("hashchange", suivreLien)

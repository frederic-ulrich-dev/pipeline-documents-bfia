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
  id("acteur").textContent = tache.humaine ? tache.acteur : "Automatique · " + tache.acteur
  for (const champ of ["geste", "avant", "apres", "source"]) {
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
    : "Cliquez sur une étape pour en savoir plus."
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
  let motif = "Les deux montants concordent"
  if (qr === null) motif = "Montant du QR absent"
  else if (qr !== total) motif = "Écart de " + francs(Math.abs(total - qr))
  resultat.textContent = (qr === total ? "OK" : "À vérifier") + " · " + motif
  id("origine-lot").textContent = id("cas").value === "original"
    ? "Exemple des 8 PDF de l’exercice" : "Simulation sur les 8 PDF · QR du 05 modifié"
  id("revues").textContent = qr === total ? "1 fiche à revoir · 7 OK" : "2 fiches à revoir · 6 OK"
  id("alerte-05").textContent = "05 · " + motif + "."
}

function centiemesDeMinute(champ) {
  const valeur = id(champ).value.trim().replace(",", ".")
  if (!valeur) return null
  if (!/^\d{1,6}(?:\.\d{1,2})?$/.test(valeur)) return NaN
  return Math.round(Number(valeur) * 100)
}

function estimerTemps() {
  const sans = centiemesDeMinute("minutes-sans")
  const avec = centiemesDeMinute("minutes-avec")
  const gain = id("gain")
  if (Number.isNaN(sans) || Number.isNaN(avec)) {
    gain.textContent = "Entrez un nombre positif ou nul, avec au plus six chiffres avant la virgule et deux après."
  } else if (sans === null || avec === null) {
    gain.textContent = "Saisissez les deux durées pour les comparer."
  } else if (sans === avec) {
    gain.textContent = "Temps de travail identique pour les deux méthodes."
  } else {
    const minutes = (Math.abs(sans - avec) / 100).toLocaleString("fr-FR")
    gain.textContent = sans > avec ? "Gain estimé de " + minutes + " min sur le lot" : minutes + " min de plus avec IA"
  }
}

function ouvrirGuide() {
  if (!guide.open) {
    if (document.querySelector("dialog[open]")) return
    guide.showModal()
  }
  if (location.hash === "#bpmn") {
    id("titre-schema").focus({ preventScroll: true })
    id("bpmn").scrollIntoView({ block: "start" })
  } else guide.scrollTop = 0
}

const liensGuide = ["#parcours", "#bpmn"]
id("temps").oninput = estimerTemps
id("cas").onchange = simuler
id("guide").onclick = ouvrirGuide
guide.onclose = () => {
  if (liensGuide.includes(location.hash)) history.replaceState(null, "", location.pathname)
  id("guide").focus({ preventScroll: true })
}
function suivreLien() {
  if (liensGuide.includes(location.hash)) ouvrirGuide()
}
estimerTemps()
simuler()
afficher()
suivreLien()
window.addEventListener("hashchange", suivreLien)

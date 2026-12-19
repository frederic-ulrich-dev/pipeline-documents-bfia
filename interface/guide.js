import { ecartsDeTemps, processus } from "./processus.js"
import { afficherProcessus, responsable } from "./bpmn.js"
import { installerPresentation } from "./presentation.js"

const id = nom => document.getElementById(nom)
const guide = id("aide")
const vues = {
  debutant: ["assiste", "simple"],
  moyen: ["assiste", "detail"],
  expert: ["assiste", "detail"],
}

function montrerEtape(tache) {
  id("nom-etape").textContent = tache.nom
  const repere = tache.numero ? "Étape " + tache.numero + " · " : ""
  id("acteur").textContent = repere + tache.acteur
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

const selection = groupe => id(groupe).querySelector('[aria-pressed="true"]').dataset.id

function changerPlan(technique) {
  id("technique").setAttribute("aria-pressed", String(technique))
  id("metier").setAttribute("aria-pressed", String(!technique))
  if (technique) choisir("scenarios", "assiste")
  id("fiche-technique").hidden = !technique
  if (technique) id("fiche-technique").open = true
  afficher()
}

function afficher() {
  const technique = id("technique").getAttribute("aria-pressed") === "true"
  const scenario = technique ? processus.technique : processus[selection("scenarios")]
  const format = selection("formats")
  const explication = format === "simple" ? "Cliquez sur une activité pour l’ouvrir."
    : technique ? "Ouvrez une activité pour retrouver le fichier et la fonction." : "17 repères pour un PDF, toutes branches comprises."
  id("contexte").textContent = scenario.contexte + " " + explication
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
        changerPlan(valeur === "expert")
      } else if (groupe === "scenarios") changerPlan(false)
      else afficher()
    }
  }
}

function voirTechnique() {
  changerPlan(true)
  id("plans").scrollIntoView({ block: "start" })
}

id("technique").onclick = voirTechnique
id("metier").onclick = () => changerPlan(false)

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
  id("revues").textContent = qr === total ? "1 facture à revoir pour son QR" : "2 factures à revoir pour leur QR"
  id("alerte-05").textContent = "05 · " + motif + "."
}

function estimerTemps() {
  const gain = id("gain")
  let ecarts
  try {
    ecarts = ecartsDeTemps(...["manuel", "sans", "avec"].map(mode => id("minutes-" + mode).value))
  } catch (erreur) {
    if (!(erreur instanceof RangeError)) throw erreur
    gain.textContent = "Entrez un nombre positif ou nul, avec au plus six chiffres avant la virgule et deux après."
    return
  }
  if (ecarts.every(valeur => valeur === null)) {
    gain.textContent = "Saisissez au moins deux durées pour comparer les scénarios."
    return
  }
  gain.replaceChildren()
  const noms = ["A → B · Apport du logiciel", "B → C · Apport de l’IA", "A → C · Gain total"]
  ecarts.forEach((valeur, i) => {
    const ligne = document.createElement("span")
    const resultat = document.createElement("strong")
    if (valeur === null) resultat.textContent = "Durée manquante"
    else if (valeur === 0) resultat.textContent = "Temps identique"
    else {
      const minutes = Math.abs(valeur).toLocaleString("fr-FR")
      resultat.textContent = minutes + (valeur < 0 ? " min de plus" : " min de moins")
      resultat.classList.toggle("surcout", valeur < 0)
    }
    ligne.append(noms[i], resultat)
    gain.append(ligne)
  })
}

const moments = [
  [3, "Classer le PDF", "Le numéro MB-1207 et le total à payer permettent de reconnaître une facture.",
    "Le classement passe de la réception au modèle entre B et C."],
  [10, "Lire le QR", "Montant encodé dans le QR",
    "Le logiciel décode le QR sans modèle. Le gain apparaît déjà entre A et B."],
  [11, "Relever le TTC", "Total imprimé sur la facture",
    "En C, le modèle lit le PDF original. Le total doit rester indépendant du montant du QR."],
  [12, "Comparer les montants", "Résultat du contrôle",
    "En B et C, la même règle compare les deux montants au centime près."],
  [16, "Inscrire la fiche", "Résultat dans le tableau",
    "Une seule fiche est créée. Le statut OK ne déclenche aucun paiement."],
]
let position = 0

function montrerMoment(index) {
  position = index
  const [numero, titre, valeur, explication] = moments[index]
  const qr = id("qr-exemple").textContent
  const ttc = francs(total)
  const verdict = id("verdict").textContent
  const valeurs = { 10: qr, 11: ttc, 12: verdict, 16: "MB-1207 · " + verdict }
  id("action-suivi").textContent = "Étape " + numero + " · " + titre
  id("valeur-suivi").textContent = valeur + (valeurs[numero] ? " · " + valeurs[numero] : "")
  id("titre-suivi").textContent = id("cas").value === "original"
    ? "Facture 05 · Menuiserie Berthoud & Fils SA" : "Facture 05 · Simulation du QR"
  const lignes = []
  for (const bouton of id("scenarios").querySelectorAll("button")) {
    const etape = processus[bouton.dataset.id].reperes[numero]
    const ligne = document.createElement("div")
    const nom = bouton.querySelector(".scenario-titre").cloneNode(true)
    const geste = document.createElement("span")
    geste.textContent = etape.nom
    ligne.append(nom, responsable(etape), geste)
    lignes.push(ligne)
  }
  id("roles-suivi").replaceChildren(...lignes)
  id("bilan-suivi").textContent = explication
  id("position-suivi").textContent = (index + 1) + " / " + moments.length
  id("precedente").disabled = index === 0
  id("suivante").textContent = index === moments.length - 1 ? "Terminer" : "Suivant"
}

id("rejouer").onclick = () => {
  montrerMoment(0)
  id("suivi").showModal()
}
id("precedente").onclick = () => montrerMoment(position - 1)
id("suivante").onclick = () => {
  if (position === moments.length - 1) id("suivi").close()
  else montrerMoment(position + 1)
}

function ouvrirGuide() {
  if (!guide.open) {
    if (document.querySelector("dialog[open]")) return
    guide.showModal()
  }
  if (location.hash === "#technique-c") {
    guide.querySelector('#niveaux [data-id="expert"]').click()
    id("technique").focus({ preventScroll: true })
    id("plans").scrollIntoView({ block: "start" })
  } else if (location.hash === "#bpmn") {
    id("titre-schema").focus({ preventScroll: true })
    id("bpmn").scrollIntoView({ block: "start" })
  } else guide.scrollTop = 0
}

const liensGuide = ["#parcours", "#bpmn", "#technique-c"]
guide.querySelector(".acces-technique").onclick = evenement => {
  if (location.hash === "#technique-c") {
    evenement.preventDefault()
    ouvrirGuide()
  }
}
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
installerPresentation(guide, { total, qr: montants.original, francs, lotsParalleles: Boolean(id("nombre")) })

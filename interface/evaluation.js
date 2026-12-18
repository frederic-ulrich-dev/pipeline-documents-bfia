// Bonus 1 · Tester la justesse et la stabilité du modèle (issue #3).
// Chaque lecture passe par /api/traiter, une à la fois, comme le bouton « Traiter ».
// Le calcul des scores est fait en Python par /api/evaluation/bilan, sans clé ni appel au modèle.
import { seance } from "./session.js"

const id = nom => document.getElementById(nom)
const depart = id("evaluation-depart")
const panneau = id("evaluation")
const ARRET = [401, 403, 404, 429]
const LIBELLES = {
  type: "Type", statut: "Statut", "qr.montant": "Montant du QR", fournisseur: "Fournisseur", date: "Date",
  numero: "Numéro", ht: "HT", tva: "TVA", ttc: "TTC", validite: "Validité", designation: "Désignation",
  quantite: "Quantité", prix: "Prix", nombre_lignes: "Nombre de lignes", erreur: "Erreur de lecture",
}

let essai = null // { plan, fichiers, justesse, stabilite, bilan, debut }
let enCours = false

function libelle(champ) {
  const ligne = champ.match(/lignes\[(\d+)\]\.(\w+)$/)
  if (ligne) return "Ligne " + ligne[1] + " · " + LIBELLES[ligne[2]]
  if (/lignes\.(\w+)$/.test(champ)) return "Lignes · " + LIBELLES[champ.split(".").pop()]
  return LIBELLES[champ] || LIBELLES[champ.split(".").pop()] || champ
}

function valeur(v) {
  if (Array.isArray(v)) return v.map(valeur).join(" ou ")
  return v === null || v === undefined ? "— (absent)" : String(v)
}

function element(balise, texte, classe) {
  const noeud = document.createElement(balise)
  if (texte !== undefined) noeud.textContent = texte
  if (classe) noeud.className = classe
  return noeud
}

function tableau(entetes, lignes) {
  const table = element("table", undefined, "evaluation-table")
  const tete = table.createTHead().insertRow()
  for (const entete of entetes) tete.append(element("th", entete))
  const corps = table.createTBody()
  for (const cellules of lignes) {
    const rang = corps.insertRow()
    for (const cellule of cellules) rang.append(cellule instanceof Node ? cellule : element("td", cellule))
  }
  return table
}

function verdict(juste) {
  return element("td", juste ? "✓ juste" : "✗ faux", juste ? "evaluation-juste" : "evaluation-faux")
}

async function demanderJson(route, corps) {
  const options = { mode: "same-origin", redirect: "error", signal: AbortSignal.timeout(30000) }
  if (corps) Object.assign(options, { method: "POST", headers: { "Content-Type": "application/json" },
                                       body: JSON.stringify(corps) })
  let reponse, donnees
  try {
    reponse = await fetch(route, options)
    donnees = await reponse.json()
  } catch {
    throw new Error("Serveur local inaccessible. Vérifiez que Python est lancé.")
  }
  if (!reponse.ok) throw new Error(donnees.erreur || "Demande refusée par le serveur local.")
  return donnees
}

async function empreinte(fichier) {
  const condense = await crypto.subtle.digest("SHA-256", await fichier.arrayBuffer())
  return Array.from(new Uint8Array(condense), octet => octet.toString(16).padStart(2, "0")).join("")
}

// Retrouve les PDF de référence dans la liste importée et vérifie qu'il s'agit bien des PDF du cours.
async function retrouver(plan) {
  const importes = seance.fichiers()
  const fichiers = new Map()
  const manquants = []
  const differents = []
  for (const { fichier, empreinte: attendue } of plan.documents) {
    const candidats = importes.filter(f => f.name === fichier)
    let trouve = null
    for (const candidat of candidats) if (await empreinte(candidat) === attendue) trouve = candidat
    if (trouve) fichiers.set(fichier, trouve)
    else (candidats.length ? differents : manquants).push(fichier)
  }
  const problemes = []
  if (manquants.length) problemes.push("Importez d’abord : " + manquants.join(", ") + ".")
  if (differents.length) problemes.push("Ces fichiers ne correspondent pas aux PDF du cours : "
    + differents.join(", ") + ". Importez le ZIP du cours.")
  return { fichiers, probleme: problemes.join(" ") }
}

function taches() {
  const { plan } = essai
  const liste = plan.documents.map(d => ({ genre: "justesse", fichier: d.fichier }))
  for (let rang = 0; rang < plan.stabilite.lectures; rang++)
    liste.push({ genre: "stabilite", fichier: plan.stabilite.fichier, rang })
  return liste
}

function faite(tache) {
  return tache.genre === "justesse" ? tache.fichier in essai.justesse : essai.stabilite[tache.rang] !== undefined
}

function restantes() {
  return essai ? taches().filter(t => !faite(t)) : []
}

function interrompu() {
  return essai && !essai.bilan && restantes().length < taches().length
}

function montrerProbleme(texte) {
  id("evaluation-probleme").textContent = texte
  id("evaluation-probleme").hidden = !texte
}

async function ouvrirDepart() {
  if (enCours || seance.occupe()) return
  id("evaluation-resume").replaceChildren(element("p", "Vérification des références et des PDF importés…"))
  montrerProbleme("")
  for (const bouton of ["evaluation-lancer", "evaluation-recommencer", "evaluation-voir"]) id(bouton).hidden = true
  depart.showModal()
  let plan
  try {
    plan = await demanderJson("/api/evaluation")
  } catch (erreur) {
    id("evaluation-resume").replaceChildren()
    return montrerProbleme(erreur.message)
  }
  id("evaluation-voir").hidden = !essai?.bilan
  const resume = [
    element("p", "Modèle testé : " + plan.modele),
  ]
  if (!plan.pret) {
    id("evaluation-resume").replaceChildren(...resume)
    const exemples = (plan.manquants || []).slice(0, 4).join(", ")
    return montrerProbleme(plan.erreur + (exemples ? " Par exemple : " + exemples + "." : ""))
  }
  const { fichiers, probleme } = await retrouver(plan)
  const reprise = interrompu() && essai.plan.appels === plan.appels
    && plan.documents.every(d => essai.fichiers.get(d.fichier) === fichiers.get(d.fichier))
  resume.push(
    element("p", "Justesse : " + plan.documents.map(d => d.fichier).join(", ") + "."),
    element("p", "Stabilité : " + plan.stabilite.lectures + " lectures complètes (tri et extraction) de "
      + plan.stabilite.fichier + "."),
    element("p", "Le test lance " + plan.appels + " appels qui peuvent être facturés sur votre compte OpenAI. "
      + "Les fiches du tableau ne sont pas modifiées.", "evaluation-cout"),
  )
  if (reprise) resume.push(element("p", "Un test interrompu peut reprendre : " + restantes().length
    + " lecture(s) restante(s) sur " + taches().length + "."))
  id("evaluation-resume").replaceChildren(...resume)
  if (probleme) return montrerProbleme(probleme)
  id("evaluation-lancer").textContent = reprise ? "Reprendre le test" : "Lancer le test"
  id("evaluation-lancer").hidden = false
  id("evaluation-recommencer").hidden = !reprise
  id("evaluation-lancer").onclick = () => demarrer(plan, fichiers, !reprise)
  id("evaluation-recommencer").onclick = () => demarrer(plan, fichiers, true)
  id("evaluation-lancer").focus()
}

function demarrer(plan, fichiers, neuf) {
  depart.close()
  if (neuf || !essai) essai = { plan, fichiers, justesse: {}, stabilite: [], bilan: null, debut: new Date() }
  seance.avecCle(executer)
}

function progression(texte) {
  id("evaluation-etat").textContent = texte
}

function entete() {
  id("evaluation-entete").textContent = "Modèle testé : " + essai.plan.modele + " · commencé le "
    + essai.debut.toLocaleString("fr-CH")
}

async function executer() {
  if (enCours || seance.occupe() || !essai) return
  enCours = true
  id("evaluation-fermer").disabled = true
  seance.reserver(true)
  id("evaluation-reprise").hidden = id("evaluation-telecharger").hidden = true
  id("evaluation-resultats").replaceChildren()
  entete()
  if (!panneau.open) panneau.showModal()
  const liste = taches()
  let arret = ""
  for (const [index, tache] of liste.entries()) {
    if (faite(tache)) continue
    progression((tache.genre === "justesse" ? "Justesse · " + tache.fichier
      : "Stabilité · lecture " + (tache.rang + 1) + " sur " + essai.plan.stabilite.lectures)
      + " · étape " + (index + 1) + " sur " + liste.length + "…")
    let fiche
    try {
      fiche = await seance.lire(essai.fichiers.get(tache.fichier))
    } catch (erreur) {
      if (erreur.statut === 401) seance.oublierCle()
      if (!erreur.statut || erreur.statut >= 500 || ARRET.includes(erreur.statut)) {
        arret = erreur.message
        break
      }
      fiche = { erreur: erreur.message } // refus limité à cette lecture : compté comme une réponse fausse
    }
    if (tache.genre === "justesse") essai.justesse[tache.fichier] = fiche
    else essai.stabilite[tache.rang] = fiche
  }
  if (arret) {
    progression("Test suspendu : " + arret + " Les " + (liste.length - restantes().length)
      + " lecture(s) déjà faites sont conservées.")
    id("evaluation-reprise").hidden = false
  } else {
    progression("Calcul du bilan…")
    try {
      essai.bilan = await demanderJson("/api/evaluation/bilan",
        { justesse: essai.justesse, stabilite: essai.stabilite })
      essai.fin = new Date()
      progression("Test terminé le " + essai.fin.toLocaleString("fr-CH") + ".")
      afficherBilan()
    } catch (erreur) {
      progression("Bilan impossible : " + erreur.message)
      id("evaluation-reprise").hidden = false
    }
  }
  enCours = false
  id("evaluation-fermer").disabled = false
  seance.reserver(false)
}

function afficherBilan() {
  const { justesse, stabilite } = essai.bilan
  const zone = id("evaluation-resultats")
  const pourcent = justesse.total ? Math.round(100 * justesse.justes / justesse.total) : 0

  const blocJustesse = element("section", undefined, "evaluation-bloc")
  blocJustesse.append(
    element("h3", "Justesse · " + justesse.justes + " valeurs justes sur " + justesse.total + " (" + pourcent + " %)"),
    element("p", "Chaque champ est comparé à la réponse relevée à la main. Le montant du QR et le TTC "
      + "ont chacun leur propre référence : relever un écart présent dans le PDF n’est pas une erreur."),
    tableau(["Champ", "Score", "Documents concernés"], justesse.champs.map(c => [
      libelle(c.champ), c.justes + " / " + c.total, element("td", c.justes === c.total ? "tous justes" : "à revoir",
        c.justes === c.total ? "evaluation-juste" : "evaluation-faux")])),
  )
  for (const doc of justesse.documents) {
    const details = element("details")
    const justes = doc.champs.filter(c => c.juste).length
    details.append(element("summary", doc.fichier + " · " + justes + " / " + doc.champs.length + " justes"
      + (doc.erreur ? " · " + doc.erreur : "")))
    details.append(tableau(["Champ", "Attendu", "Obtenu", ""], doc.champs.map(c => [
      libelle(c.champ), valeur(c.attendu), valeur(c.obtenu), verdict(c.juste)])))
    blocJustesse.append(details)
  }

  const blocStabilite = element("section", undefined, "evaluation-bloc")
  const confiance = stabilite.confiance
  blocStabilite.append(
    element("h3", "Stabilité · " + stabilite.identiques + " lectures identiques sur " + stabilite.lectures),
    element("p", stabilite.fichier + " relu " + stabilite.lectures + " fois avec le même modèle et les mêmes "
      + "consignes. " + (stabilite.variables.length
        ? "Champs qui varient : " + stabilite.variables.map(libelle).join(", ") + "."
        : "Aucun champ ne varie.")
      + (confiance ? " Confiance du tri entre " + confiance.min.toFixed(2) + " et " + confiance.max.toFixed(2)
        + " (affichée, non comptée)." : "")),
    tableau(["Champ", "Identiques", "Réponses obtenues"], stabilite.champs.map(c => [
      libelle(c.champ),
      element("td", c.identiques + " / " + stabilite.lectures,
        c.identiques === stabilite.lectures ? "evaluation-juste" : "evaluation-faux"),
      c.variantes.map(v => valeur(v.valeur) + " ×" + v.nombre).join(" · ")])),
  )
  zone.replaceChildren(blocJustesse, blocStabilite)
  id("evaluation-telecharger").hidden = false
}

function telecharger() {
  if (!essai?.bilan) return
  const contenu = { ...essai.bilan, debut: essai.debut.toISOString(), fin: essai.fin.toISOString() }
  const lien = element("a")
  lien.href = URL.createObjectURL(new Blob([JSON.stringify(contenu, null, 2)], { type: "application/json" }))
  lien.download = "bilan-" + essai.bilan.modele + "-" + essai.fin.toISOString().slice(0, 10) + ".json"
  lien.click()
  setTimeout(() => URL.revokeObjectURL(lien.href), 1000)
}

id("tester").onclick = ouvrirDepart
id("evaluation-voir").onclick = () => {
  depart.close()
  entete()
  progression("Test terminé le " + essai.fin.toLocaleString("fr-CH") + ".")
  afficherBilan()
  panneau.showModal()
}
id("evaluation-reprendre").onclick = () => seance.avecCle(executer)
id("evaluation-telecharger").onclick = telecharger
id("evaluation-fermer").onclick = () => { if (!enCours) panneau.close() }
panneau.addEventListener("cancel", e => { if (enCours) e.preventDefault() })

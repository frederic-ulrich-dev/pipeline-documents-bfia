import { afficherFiche, ligne } from "./fiche.js"
import { ouvrirLecteur } from "./lecteur.js"

const id = nom => document.getElementById(nom)
const pieces = []
const acces = id("acces")
const entree = id("fichiers")
let selection
let filtre = false
let occupe = false
let cle = ""
let coffre = "absente"
let suite

function informer(message = "", erreur = false) {
  id("message").textContent = message
  id("message").classList.toggle("incident", erreur)
}

function aRevoir(doc) {
  return doc.erreur || doc.echecLocal || doc.fiche?.statut === "à vérifier" ||
    (!doc.fiche && doc.apercu?.lecture?.alertes.length)
}

function enAttente() {
  return pieces.filter(doc => !doc.fiche)
}

function choisir(doc) {
  if (filtre && !aRevoir(doc)) filtre = false
  selection = doc
  afficher()
  if (matchMedia("(max-width: 960px)").matches) id("fiche").scrollIntoView({ block: "start" })
  else id("liste").querySelector(".actif button")?.focus({ preventScroll: true })
}

function afficher() {
  const alertes = pieces.filter(aRevoir)
  const visibles = filtre ? alertes : pieces
  if (!visibles.includes(selection)) selection = visibles[0]
  const restant = enAttente().length
  id("accueil").hidden = pieces.length > 0
  id("actions").hidden = id("bureau").hidden = !pieces.length
  id("tous").textContent = "Tous · " + pieces.length
  id("filtre").textContent = "À vérifier · " + alertes.length
  id("tous").setAttribute("aria-pressed", String(!filtre))
  id("filtre").setAttribute("aria-pressed", String(filtre))
  id("lancer").disabled = occupe || !restant || filtre
  id("lancer").title = filtre ? "Affichez toutes les pièces pour traiter le lot." : ""
  id("lancer").textContent = occupe ? "En cours…" : restant === 0 ? "Lot traité"
    : restant === 1 ? "Traiter 1 PDF" : "Traiter les " + restant + " PDF"
  for (const nom of ["ajouter", "choisir", "vider", "reglages", "tester"]) id(nom).disabled = occupe
  id("reglages").querySelector("span").textContent = cle ? "Clé en mémoire"
    : coffre === "enregistree" ? "Clé enregistrée" : "Clé OpenAI"
  id("vide").hidden = !!visibles.length
  id("liste").replaceChildren(...visibles.map(doc => ligne(doc, doc === selection, () => choisir(doc))))
  const courant = selection
  afficherFiche(id("fiche"), courant, {
    confirmer: type => demander([courant], type),
    retirer: () => demanderRetrait(courant),
    lire: () => lire(courant),
    consulter: () => ouvrirLecteur(courant, pieces, choisir),
    traiter: () => demander([courant]),
  }, occupe)
}

async function requete(route, fichier, type, lecteur = true) {
  const headers = { "Content-Type": route === "lot" ? "application/zip" : "application/pdf" }
  headers["X-Fichier"] = encodeURIComponent(fichier.name)
  if (lecteur && route !== "lot") headers["X-Lecteur"] = "1"
  if (route === "traiter" && cle) headers.Authorization = "Bearer " + cle
  if (type) headers["X-Type"] = type
  let reponse, donnees
  try {
    reponse = await fetch("/api/" + route, {
      method: "POST", headers, body: fichier, mode: "same-origin", redirect: "error",
      signal: AbortSignal.timeout(150000),
    })
    donnees = await reponse.json()
  } catch {
    throw new Error("Serveur local inaccessible ou délai dépassé. Vérifiez que Python est lancé.")
  }
  if (!reponse.ok) {
    const erreur = new Error(donnees.erreur || "Le document n’a pas pu être lu.")
    erreur.statut = reponse.status
    throw erreur
  }
  return donnees
}

async function lire(doc) {
  doc.lecture = true
  doc.echecLocal = ""
  afficher()
  try {
    doc.apercu = await requete("apercu", doc.fichier)
  } catch (erreur) {
    doc.echecLocal = erreur.message
  } finally {
    doc.lecture = false
    afficher()
  }
}

function regler(action) {
  suite = action
  id("cle").value = ""
  id("oublier").hidden = !cle
  id("but").textContent = action
    ? "Valider lance le traitement des pièces choisies."
    : "La lecture locale est disponible sans clé. La clé permet de lancer le tri et l’extraction."
  id("avis-cle").textContent = coffre === "enregistree"
    ? "Une clé chiffrée est enregistrée sur ce serveur. Une clé collée ici la remplace pour cette séance."
    : "La clé reste en mémoire pour cette séance. Pour ne plus la recoller : python coffre.py enregistrer."
  acces.showModal()
  id("cle").focus()
}

// Clé gardée chiffrée côté serveur (coffre.py) : la page ne la voit jamais, elle sait seulement si elle existe.
async function consulterCoffre() {
  try {
    const reponse = await fetch("/api/session", { mode: "same-origin", redirect: "error" })
    coffre = (await reponse.json()).cle || "absente"
  } catch {
    coffre = "absente"
  }
  if (coffre === "illisible") informer("Le coffre de la clé ne s’ouvre pas sur ce serveur. Collez une clé ou enregistrez-la à nouveau.", true)
  afficher()
}

// Une clé refusée par OpenAI est oubliée, qu'elle vienne de la page ou du coffre.
function oublierCle() {
  if (!cle) coffre = "refusee"
  cle = ""
}

function demander(lot, type) {
  if (occupe || !lot.length) return
  if (!cle && coffre !== "enregistree") regler(() => traiter(lot, type))
  else traiter(lot, type)
}

async function traiter(lot, type) {
  occupe = true
  filtre = false
  let faits = 0
  let arret
  for (const doc of lot) {
    doc.erreur = ""
    doc.enCours = true
    selection = doc
    informer("Traitement · " + (faits + 1) + " sur " + lot.length + " · " + doc.fichier.name)
    afficher()
    try {
      doc.fiche = await requete("traiter", doc.fichier, type)
      faits++
    } catch (erreur) {
      doc.erreur = erreur.message
      if (erreur.statut === 401) oublierCle()
      if (!erreur.statut || erreur.statut >= 500 || [401, 403, 404, 429].includes(erreur.statut))
        arret = "Traitement suspendu. " + erreur.message
      else faits++
    } finally {
      doc.enCours = false
    }
    if (arret) break
  }
  occupe = false
  selection = arret ? selection : lot.find(aRevoir) || lot[0]
  const erreurs = lot.filter(doc => doc.erreur).length
  informer(arret || (erreurs
    ? "Traitement terminé avec " + erreurs + " erreur(s). Les pièces en erreur peuvent être relancées."
    : "Traitement terminé. Sélectionnez une ligne pour consulter sa fiche."), !!erreurs)
  afficher()
}

async function ajouter(fichier) {
  let contenu
  for (const doc of pieces) {
    if (doc.fichier.name !== fichier.name || doc.fichier.size !== fichier.size) continue
    contenu ??= new Uint8Array(await fichier.arrayBuffer())
    const precedent = new Uint8Array(await doc.fichier.arrayBuffer())
    if (contenu.every((octet, i) => octet === precedent[i]))
      throw new Error("Pièce déjà présente dans la liste.")
  }
  if (pieces.length >= 20 || pieces.reduce((s, doc) => s + doc.fichier.size, fichier.size) > 24 * 1024 ** 2)
    throw new Error("Limite de 20 PDF et 24 Mo par lot.")
  const doc = { fichier, lien: URL.createObjectURL(fichier.slice(0, fichier.size, "application/pdf")) }
  pieces.push(doc)
  return doc
}

async function importer(fichiers) {
  if (occupe || !fichiers.length) return
  occupe = true
  informer("Ouverture locale des fichiers…")
  afficher()
  const erreurs = []
  const debut = pieces.length
  let premier
  for (const fichier of fichiers) {
    try {
      if (fichier.size === 0 || fichier.size > 8 * 1024 ** 2) throw new Error("Fichier vide ou supérieur à 8 Mo.")
      if (/\.zip$/i.test(fichier.name)) {
        const archive = await requete("lot", fichier)
        for (const piece of archive.fichiers) {
          try {
            const contenu = Uint8Array.from(atob(piece.contenu), c => c.charCodeAt(0))
            const doc = await ajouter(new File([contenu], piece.nom, { type: "application/pdf" }))
            premier ??= doc
          } catch (erreur) {
            erreurs.push(piece.nom + " · " + erreur.message)
          }
        }
      } else {
        if (!/\.pdf$/i.test(fichier.name) || await fichier.slice(0, 5).text() !== "%PDF-")
          throw new Error("Sélectionnez un PDF valide ou un ZIP.")
        const doc = await ajouter(fichier)
        premier ??= doc
      }
    } catch (erreur) {
      erreurs.push(fichier.name + " · " + erreur.message)
    }
  }
  if (premier) selection = premier
  filtre = false
  for (const doc of pieces.slice(debut)) {
    informer("Lecture locale · " + doc.fichier.name)
    await lire(doc)
  }
  occupe = false
  informer(erreurs.length ? erreurs.join(" / ") : "Lecture locale sans clé. « Traiter » envoie à OpenAI le texte puis le PDF des pièces classées, courriers compris.", !!erreurs.length)
  afficher()
}

function demanderRetrait(doc) {
  const fenetre = id("retrait")
  id("piece-retrait").textContent = doc.fichier.name
  id("confirmer-retrait").onclick = () => {
    fenetre.close()
    retirer(doc)
  }
  fenetre.showModal()
}

id("retrait").onclose = () => {
  id("confirmer-retrait").onclick = null
  id("piece-retrait").textContent = ""
}

function retirer(doc) {
  const index = pieces.indexOf(doc)
  if (index === -1 || occupe || doc.lecture) return
  URL.revokeObjectURL(doc.lien)
  pieces.splice(index, 1)
  if (!pieces.some(aRevoir)) filtre = false
  selection = pieces[index] || pieces[index - 1] || null
  informer()
  afficher()
  if (pieces.length) id("liste").querySelector(".actif button")?.focus()
  else id("choisir").focus()
}

id("choisir").onclick = id("ajouter").onclick = () => entree.click()
entree.onchange = () => {
  const fichiers = Array.from(entree.files)
  entree.value = ""
  importer(fichiers)
}
id("reglages").onclick = () => regler()
id("lancer").onclick = () => demander(enAttente())
id("tous").onclick = () => { filtre = false; afficher() }
id("filtre").onclick = () => { filtre = true; afficher() }
id("vider").onclick = () => id("confirmation").showModal()
id("confirmer").onclick = () => {
  id("confirmation").close()
  for (const doc of pieces) URL.revokeObjectURL(doc.lien)
  pieces.length = 0
  filtre = false
  selection = null
  informer()
  afficher()
  id("choisir").focus()
}
for (const bouton of document.querySelectorAll(".quitter")) bouton.onclick = () => bouton.closest("dialog").close()

id("configuration").onsubmit = e => {
  e.preventDefault()
  const saisie = id("cle").value.trim()
  if (!/^[!-~]{8,512}$/.test(saisie)) {
    id("avis-cle").textContent = "Vérifiez la clé saisie, sans espace."
    return
  }
  cle = saisie
  const action = suite
  acces.close()
  afficher()
  if (action) action()
}
acces.onclose = () => { suite = null; id("cle").value = "" }
id("oublier").onclick = () => {
  cle = ""
  acces.close()
  afficher()
  informer("Clé retirée de cette séance.")
}
window.addEventListener("pagehide", () => { cle = ""; id("cle").value = "" })
window.addEventListener("pageshow", () => consulterCoffre())
window.addEventListener("dragover", e => {
  e.preventDefault()
  if (!occupe) document.body.classList.add("depot")
})
window.addEventListener("dragleave", e => {
  if (!e.relatedTarget) document.body.classList.remove("depot")
})
window.addEventListener("drop", e => {
  e.preventDefault()
  document.body.classList.remove("depot")
  if (!document.querySelector("dialog[open]")) importer(Array.from(e.dataTransfer.files))
})

// Bonus 1 · accès limité pour le test de justesse et de stabilité (interface/evaluation.js).
// La clé n'est jamais transmise : evaluation.js demande une lecture comme le bouton « Traiter ».
export const seance = {
  fichiers: () => pieces.map(doc => doc.fichier),
  occupe: () => occupe,
  avecCle: action => { if (cle || coffre === "enregistree") action(); else regler(action) },
  reserver: etat => { occupe = etat; afficher() },
  oublierCle: () => { oublierCle(); afficher() },
  lire: fichier => requete("traiter", fichier, undefined, false),
}

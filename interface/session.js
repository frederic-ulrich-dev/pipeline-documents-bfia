import { afficherFiche, aRevoir, lectureDe, ligne } from "./fiche.js"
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
// Le logo affiche l'accueil sans rien effacer ; « Retour à la boîte » y revient.
let vueAccueil = false

// Mémoire de l'onglet : les pièces et leurs fiches survivent à l'actualisation de la page.
// Elles restent dans le navigateur (IndexedDB), liées à cet onglet (sessionStorage) :
// fermer l'onglet coupe le lien, et les restes d'onglets fermés sont effacés à la visite suivante.
const OUBLI = 60 * 60 * 1000
const hasard = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), o => o.toString(16).padStart(2, "0")).join("")
const seanceId = sessionStorage.getItem("bfia-seance") || hasard()
sessionStorage.setItem("bfia-seance", seanceId)
let base

function ouvrirBase() {
  base ??= new Promise((ok, echec) => {
    const demande = indexedDB.open("boite-reception", 1)
    demande.onupgradeneeded = () => demande.result.createObjectStore("pieces", { keyPath: "cle" })
    demande.onsuccess = () => ok(demande.result)
    demande.onerror = () => echec(demande.error)
  })
  return base
}

async function magasin(mode, action) {
  try {
    const transaction = (await ouvrirBase()).transaction("pieces", mode)
    const resultat = action(transaction.objectStore("pieces"))
    await new Promise((ok, echec) => {
      transaction.oncomplete = ok
      transaction.onerror = transaction.onabort = () => echec(transaction.error)
    })
    return resultat
  } catch {
    return null
  }
}

// Les octets bruts, pas l'objet File : Safari refuse parfois d'enregistrer un File dans IndexedDB.
async function memoriser(doc) {
  doc.cle ??= seanceId + ":" + hasard()
  doc.rang ??= Date.now() + Math.random()
  try {
    doc.octets ??= await doc.fichier.arrayBuffer()
  } catch {
    return null
  }
  if (!pieces.includes(doc)) return
  const { cle, rang, octets, fiche, apercu, erreur } = doc
  return magasin("readwrite", store => store.put({
    cle, seance: seanceId, rang, maj: Date.now(), nom: doc.fichier.name, octets, fiche, apercu, erreur,
  }))
}

function oublier(docs) {
  return magasin("readwrite", store => { for (const doc of docs) if (doc.cle) store.delete(doc.cle) })
}

async function restaurer() {
  const tout = await magasin("readonly", store => {
    const demande = store.getAll()
    return { get valeur() { return demande.result || [] } }
  })
  if (!tout) return
  const lignes = tout.valeur
  const perimees = lignes.filter(l => l.seance !== seanceId && Date.now() - l.maj > OUBLI)
  if (perimees.length) await magasin("readwrite", store => { for (const l of perimees) store.delete(l.cle) })
  const miennes = lignes.filter(l => l.seance === seanceId && (l.octets || l.fichier)).sort((a, b) => a.rang - b.rang)
  for (const l of miennes) {
    const fichier = l.octets ? new File([l.octets], l.nom, { type: "application/pdf" }) : l.fichier
    pieces.push({
      cle: l.cle, rang: l.rang, fichier, octets: l.octets, fiche: l.fiche, apercu: l.apercu, erreur: l.erreur,
      lien: URL.createObjectURL(fichier.slice(0, fichier.size, "application/pdf")),
    })
  }
  if (miennes.length) {
    selection = pieces.find(aRevoir) || pieces[0]
    informer(miennes.length + " pièce(s) retrouvée(s) après l’actualisation.")
  }
  afficher()
}

function informer(message = "", erreur = false) {
  id("message").textContent = message
  id("message").classList.toggle("incident", erreur)
}

function enAttente() {
  return pieces.filter(doc => !doc.fiche)
}

// Nombre de pièces à envoyer au prochain lancement (vide = toutes les pièces en attente).
function aTraiter() {
  const attente = enAttente()
  const choix = parseInt(id("nombre").value, 10)
  return choix > 0 ? attente.slice(0, choix) : attente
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
  const restant = aTraiter().length
  id("nombre").max = String(Math.max(enAttente().length, 1))
  id("nombre").disabled = occupe
  if (!pieces.length) vueAccueil = false
  id("accueil").hidden = pieces.length > 0 && !vueAccueil
  id("actions").hidden = id("bureau").hidden = !pieces.length || vueAccueil
  id("retour-boite").hidden = !pieces.length
  id("retour-boite").textContent = "Retour à la boîte · " + pieces.length + (pieces.length > 1 ? " pièces" : " pièce")
  id("tous").textContent = "Tous · " + pieces.length
  id("filtre").textContent = "À vérifier · " + alertes.length
  id("tous").setAttribute("aria-pressed", String(!filtre))
  id("filtre").setAttribute("aria-pressed", String(filtre))
  id("lancer").disabled = occupe || !restant || filtre
  id("lancer").title = filtre ? "Affichez toutes les pièces pour traiter le lot." : ""
  id("lancer").textContent = occupe ? "En cours…" : restant === 0 ? "Lot traité"
    : restant === 1 ? "Traiter 1 PDF" : "Traiter les " + restant + " PDF"
  for (const nom of ["ajouter", "choisir", "vider", "reglages", "tester"]) id(nom).disabled = occupe
  const libelleCle = cle ? "Clé en mémoire"
    : coffre === "enregistree" ? "Clé enregistrée" : "Clé OpenAI"
  id("reglages").querySelector("span").textContent = libelleCle
  id("reglages").setAttribute("aria-label", libelleCle)
  id("vide").hidden = !!visibles.length
  id("liste").replaceChildren(...visibles.map(doc => ligne(doc, doc === selection, () => choisir(doc))))
  const courant = selection
  afficherFiche(id("fiche"), courant, {
    confirmer: type => demander([courant], type),
    retirer: () => demanderRetrait(courant),
    lire: () => lire(courant),
    consulter: () => explorer(courant),
    traiter: () => demander([courant]),
  }, occupe)
}

async function explorer(doc) {
  if (!lectureDe(doc)) await lire(doc)
  if (doc !== selection || occupe || document.querySelector("dialog[open]")) return
  if (lectureDe(doc)) ouvrirLecteur(doc, pieces, choisir)
  else if (!doc.echecLocal) informer("Relancez le serveur de cette version pour activer le lecteur.", true)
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
    for (let essai = 1; ; essai++) {
      try {
        doc.apercu = await requete("apercu", doc.fichier)
        break
      } catch (erreur) {
        if (erreur.statut !== 429 || essai >= 20) throw erreur
        informer("Lecture locale · serveur occupé, nouvel essai dans quelques secondes…")
        await pause(5000)
      }
    }
    await memoriser(doc)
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

// Traitement en parallèle : PARALLELE pièces à la fois (le serveur en accepte 2, voir serveur.py).
// Un serveur occupé (429) ou une panne passagère (5xx, réseau) : on attend puis on réessaie.
// Clé refusée ou accès interdit (401, 403, 404) : le lot s'arrête, inutile d'insister.
const PARALLELE = 2
const ESSAIS = 5
const pause = ms => new Promise(fin => setTimeout(fin, ms))

async function traiterUne(doc, type) {
  for (let essai = 1; ; essai++) {
    try {
      doc.fiche = await requete("traiter", doc.fichier, type)
      doc.erreur = ""
      return
    } catch (erreur) {
      // 429 : la limite de 30 traitements par minute se libère d'elle-même, on patiente plus longtemps.
      if (erreur.statut === 429 && essai < 3 * ESSAIS) {
        await pause(8000)
        continue
      }
      const passager = !erreur.statut || erreur.statut >= 500
      if (passager && essai < ESSAIS) {
        await pause(Math.min(4000 * essai, 20000))
        continue
      }
      doc.erreur = erreur.message
      if (erreur.statut === 401) oublierCle()
      if ([401, 403, 404].includes(erreur.statut)) throw erreur
      return
    }
  }
}

async function traiter(lot, type) {
  occupe = true
  filtre = false
  const file = lot.slice()
  let faits = 0
  let arret
  for (const doc of lot) doc.erreur = ""
  if (!lot.includes(selection)) selection = lot[0]
  const suivre = () => informer("Traitement en parallèle · " + faits + " sur " + lot.length + " terminés"
    + (file.length ? " · " + file.length + " en attente" : ""))
  suivre()
  afficher()
  const ouvrier = async () => {
    while (!arret && file.length) {
      const doc = file.shift()
      doc.enCours = true
      afficher()
      try {
        await traiterUne(doc, type)
      } catch (erreur) {
        arret = "Traitement suspendu. " + erreur.message
      } finally {
        doc.enCours = false
        await memoriser(doc)
      }
      faits++
      suivre()
      afficher()
      window.dispatchEvent(new Event("consommation"))
    }
  }
  await Promise.all(Array.from({ length: Math.min(PARALLELE, lot.length) }, ouvrier))
  occupe = false
  window.dispatchEvent(new Event("consommation"))
  if (!arret && !selection?.fiche) selection = lot.find(aRevoir) || lot[0]
  const erreurs = lot.filter(doc => doc.erreur).length
  informer(arret || (erreurs
    ? "Traitement terminé avec " + erreurs + " erreur(s). Les pièces en erreur peuvent être relancées."
    : "Traitement terminé. Sélectionnez une ligne pour consulter sa fiche."), !!(arret || erreurs))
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
  if (pieces.length >= 200 || pieces.reduce((s, doc) => s + doc.fichier.size, fichier.size) > 24 * 1024 ** 2)
    throw new Error("Limite de 200 PDF et 24 Mo par lot.")
  const doc = { fichier, lien: URL.createObjectURL(fichier.slice(0, fichier.size, "application/pdf")) }
  pieces.push(doc)
  await memoriser(doc)
  return doc
}

async function importer(fichiers) {
  if (occupe || !fichiers.length) return
  occupe = true
  vueAccueil = false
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
  const ajoutees = pieces.slice(debut)
  for (const doc of ajoutees) {
    informer("Lecture locale · " + doc.fichier.name)
    await lire(doc)
  }
  const echecs = ajoutees.filter(doc => doc.echecLocal).length
  if (echecs) erreurs.push(echecs + " aperçu(s) indisponible(s). Sélectionnez « À vérifier » pour les reprendre.")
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
  oublier([doc])
  if (!pieces.some(aRevoir)) filtre = false
  selection = pieces[index] || pieces[index - 1] || null
  informer()
  afficher()
  if (pieces.length) id("liste").querySelector(".actif button")?.focus()
  else id("choisir").focus()
}

id("choisir").onclick = id("ajouter").onclick = () => entree.click()
id("logo").onclick = evenement => {
  evenement.preventDefault()
  for (const fenetre of document.querySelectorAll("dialog[open]")) fenetre.close()
  if (location.hash) history.replaceState(null, "", location.pathname)
  vueAccueil = true
  informer()
  afficher()
  window.scrollTo({ top: 0 })
}
id("retour-boite").onclick = () => {
  vueAccueil = false
  afficher()
  id("liste").querySelector(".actif button")?.focus()
}
entree.onchange = () => {
  const fichiers = Array.from(entree.files)
  entree.value = ""
  importer(fichiers)
}
id("reglages").onclick = () => regler()
id("lancer").onclick = () => demander(aTraiter())
id("nombre").oninput = () => afficher()
id("tous").onclick = () => { filtre = false; afficher() }
id("filtre").onclick = () => { filtre = true; afficher() }
id("vider").onclick = () => id("confirmation").showModal()
id("confirmer").onclick = () => {
  id("confirmation").close()
  for (const doc of pieces) URL.revokeObjectURL(doc.lien)
  oublier(pieces.slice())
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
restaurer()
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

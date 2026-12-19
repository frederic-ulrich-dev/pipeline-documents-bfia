import { creer, icone, lectureDe, taux } from "./fiche.js"

const id = nom => document.getElementById(nom)
const fenetre = id("lecteur")
const feuille = id("feuille")
const panneau = id("contenu-fiche")
const papier = id("papier")
const positions = new WeakMap()
const etats = {
  anomalie: "Anomalie", incertain: "À confirmer", inconnu: "Non analysée",
  controle: "Contrôlée", description: "Descriptive",
}
let documentLu, lecture, zones, index, courant, position, epingle, filtre, minuterie
let zoom = 100
let demande, adresseImage

function noter(element, etat) {
  element.dataset.etat = etat
  if (element.tagName === "SPAN") element.textContent = etats[etat]
  return element
}

function couverture() {
  const c = lecture.couverture
  id("score-lecture").textContent = taux(c)
  id("total-zones").textContent = c.analysees + "/" + c.total + " zones analysées"
  id("segments").replaceChildren()
  id("etats").replaceChildren()
  for (const [etat, nom] of Object.entries(etats)) {
    const effectif = c.etats[etat]
    const segment = noter(creer("div"), etat)
    segment.style.flexGrow = effectif
    id("segments").append(segment)
    const bouton = noter(creer("button", nom), etat)
    bouton.dataset.filtre = etat
    bouton.append(creer("b", effectif))
    bouton.disabled = !effectif
    bouton.onclick = () => lister(etat)
    id("etats").append(bouton)
  }
}

function marquer() {
  for (const repere of feuille.querySelectorAll("button")) {
    const selection = repere.dataset.zone === courant?.id
    repere.setAttribute("aria-pressed", String(selection && epingle))
    repere.classList.toggle("visee", selection)
    repere.classList.toggle("associee", !!courant?.liens?.includes(repere.dataset.zone))
    repere.classList.toggle("reperee", !!filtre && (filtre === "tout" || filtre === repere.dataset.etat))
  }
}

function basculerListe(etat) {
  filtre = etat
  id("inventaire").hidden = !filtre
  id("inspection").hidden = !!filtre || !courant
  for (const b of id("etats").children) b.setAttribute("aria-pressed", String(b.dataset.filtre === etat))
  id("toutes-zones").setAttribute("aria-pressed", String(etat === "tout"))
  panneau.scrollTop = id("panneau").scrollTop = 0
  marquer()
}

function lister(etat) {
  clearTimeout(minuterie)
  if (filtre === etat && courant) return basculerListe(null)
  const liste = id("liste-zones")
  liste.replaceChildren()
  id("libelle-liste").textContent = etats[etat] || "Toutes les zones"
  id("retour-detail").hidden = !courant
  for (const z of zones) {
    if (etat !== "tout" && z.etat !== etat) continue
    const item = noter(creer("button"), z.etat)
    item.append(creer("small", "p. " + z.page + " · " + etats[z.etat] + " · " + z.titre),
      creer("span", z.texte))
    item.onclick = () => rejoindre(z)
    liste.append(item)
  }
  basculerListe(etat)
}

function fixer(valeur) {
  epingle = valeur
  id("fixer").setAttribute("aria-pressed", String(epingle))
  id("fixer").querySelector("span").textContent = epingle ? "Libérer" : "Épingler"
  id("geste-lecture").textContent = epingle ? "Zone épinglée. Cliquez sur une autre zone ou appuyez sur Échap."
    : "Survolez une zone pour la lire. Cliquez pour l’épingler."
  marquer()
}

function decrire(z, fixe) {
  clearTimeout(minuterie)
  courant = z
  basculerListe(null)
  fixer(fixe)
  if (!z) return
  noter(id("etat-zone"), z.etat)
  const detail = id("detail-zone")
  detail.dataset.etat = z.etat
  const voir = creer("button", "Voir sur le PDF")
  voir.id = "voir-zone"
  voir.onclick = () => rejoindre(z)
  detail.replaceChildren(creer("h3", z.titre), creer("strong", z.valeur, z.valeur.length > 30 ? "long" : ""),
    creer("small", z.source + " · Page " + z.page), voir, creer("p", z.detail, "explication"))
  if (z.attendu) detail.append(creer("small", "Adresse de référence"), creer("p", z.attendu))
  if (z.explication) detail.append(creer("small", "Interprétation du modèle"), creer("p", z.explication))
  if (z.action) detail.append(creer("h4", "À la réception"), creer("p", z.action))
  if (z.liens?.length) {
    detail.append(creer("h4", "Retrouver sur le PDF"))
    for (const lien of z.liens) {
      const autre = index.get(lien)
      if (!autre) continue
      const bouton = creer("button", autre.titre)
      bouton.dataset.lien = lien
      bouton.append(creer("span", autre.valeur), icone("avance"))
      bouton.onclick = () => rejoindre(autre)
      detail.append(bouton)
    }
  }
  if (z.texte !== z.valeur && z.type !== "qr")
    detail.append(creer("small", "Texte de la zone"), creer("blockquote", z.texte))
}

function repere(z) {
  const b = noter(creer("button"), z.etat)
  b.dataset.zone = z.id
  b.dataset.champ = z.champ || "passage"
  b.setAttribute("aria-label", [z.titre, z.valeur, etats[z.etat]].join(" · "))
  const [x, y, l, h] = z.rect
  for (const [prop, v] of Object.entries({ left: x, top: y, width: l, height: h })) b.style[prop] = v * 100 + "%"
  b.onpointerenter = e => {
    if (!epingle && !filtre && e.pointerType === "mouse" && courant !== z) {
      clearTimeout(minuterie)
      minuterie = setTimeout(() => decrire(z, false), 105)
    }
  }
  b.onpointerleave = () => clearTimeout(minuterie)
  b.onfocus = () => { if (!epingle && !filtre && b.matches(":focus-visible")) decrire(z, false) }
  b.onclick = () => decrire(z, !epingle || z !== courant || !!filtre)
  return b
}

function libererPage() {
  clearTimeout(minuterie)
  demande?.abort()
  demande = null
  if (adresseImage) URL.revokeObjectURL(adresseImage)
  adresseImage = null
  feuille.hidden = true
  feuille.replaceChildren()
}

function appliquerZoom(niveau, recentrer = true) {
  zoom = Math.max(50, Math.min(250, niveau))
  feuille.style.width = zoom + "%"
  id("echelle").textContent = zoom + " %"
  id("zoom-moins").disabled = zoom <= 50
  id("zoom-plus").disabled = zoom >= 250
  if (recentrer) {
    const cible = feuille.querySelector(".visee")
    cible?.scrollIntoView({ block: "center", inline: "center" })
  }
}

function avis(page) {
  const avertissements = [page.avertissement]
  if (!page.avertissement && lecture.couverture.pourcentage == null)
    avertissements.push("Une autre page est incomplète. Couverture indéterminée.")
  if (lecture.non_liees) avertissements.push("Emplacement à confirmer pour " + lecture.non_liees + " extrait(s).")
  if (documentLu.erreur) avertissements.push("Extraction interrompue. Lecture locale uniquement.")
  if (lecture.destinataire && !lecture.destinataire.ids.length)
    avertissements.push(lecture.destinataire.titre + " · " + lecture.destinataire.detail)
  id("avis-lecture").textContent = avertissements.filter(Boolean).join(" ")
  id("avis-lecture").hidden = !id("avis-lecture").textContent
}

async function ouvrirPage(numero, cible, reprise) {
  libererPage()
  position = numero
  const page = lecture.pages[numero - 1]
  const controle = demande = new AbortController()
  id("pagination").textContent = numero + " / " + lecture.pages.length
  id("page-avant").disabled = numero === 1
  id("page-apres").disabled = numero === lecture.pages.length
  const message = id("attente-page")
  message.replaceChildren("Affichage de la page…")
  message.hidden = false
  avis(page)
  const defaut = page.zones.find(z => z.etat === "anomalie") ||
    page.zones.find(z => ["inscription", "validite", "ttc"].includes(z.champ)) || page.zones[0]
  decrire(cible || defaut, !!cible)
  id("toutes-zones").disabled = !zones.length
  try {
    const r = await fetch("/api/page", {
      method: "POST", body: documentLu.fichier, redirect: "error", mode: "same-origin",
      headers: { "Content-Type": "application/pdf", "X-Page": String(numero) },
      signal: AbortSignal.any([controle.signal, AbortSignal.timeout(30000)]),
    })
    if (!r.ok) throw new Error()
    const blob = await r.blob()
    if (demande !== controle) return false
    const image = creer("img")
    image.alt = "Page " + numero + " du document original"
    image.src = adresseImage = URL.createObjectURL(blob)
    await image.decode()
    if (demande !== controle) return false
    feuille.replaceChildren(image, ...page.zones.map(repere))
    message.hidden = true
    feuille.hidden = false
    papier.scrollTo(reprise?.x || 0, reprise?.y || 0)
    marquer()
    return true
  } catch {
    if (demande !== controle) return false
    const bouton = creer("button", "Réessayer")
    bouton.onclick = () => ouvrirPage(numero, cible)
    message.replaceChildren("La page n’a pas pu être affichée.", bouton)
    return false
  }
}

async function rejoindre(z) {
  if (z.page !== position || feuille.hidden) {
    if (!await ouvrirPage(z.page, z)) return
  } else decrire(z, true)
  const repere = feuille.querySelector(".visee")
  repere?.focus({ preventScroll: true })
  repere?.scrollIntoView({ block: "center", inline: "center" })
}

function memoriser() {
  if (lecture && !feuille.hidden)
    positions.set(lecture, { page: position, zoom, x: papier.scrollLeft, y: papier.scrollTop })
}

function ouvrir(doc) {
  memoriser()
  documentLu = doc
  lecture = lectureDe(doc)
  zones = lecture.pages.flatMap(p => p.zones)
  index = new Map(zones.map(z => [z.id, z]))
  id("fichier-lu").href = doc.lien
  id("mode-lecture").textContent = lecture.modele ? "Analyse enrichie" : "Lecture locale"
  id("liste-zones").replaceChildren()
  id("detail-zone").replaceChildren()
  couverture()
  const reprise = positions.get(lecture)
  appliquerZoom(reprise?.zoom || 100, false)
  ouvrirPage(reprise?.page || 1, null, reprise)
}

export function ouvrirLecteur(doc, pieces, choisir) {
  const choix = id("document-lu")
  const disponibles = pieces.filter(lectureDe)
  choix.replaceChildren(...disponibles.map((d, i) => new Option(d.fichier.name, i)))
  choix.value = disponibles.indexOf(doc)
  choix.onchange = () => ouvrir(disponibles[choix.selectedIndex])
  fenetre.onclose = () => {
    const selection = documentLu
    memoriser()
    libererPage()
    choix.onchange = fenetre.onclose = null
    choix.replaceChildren()
    id("liste-zones").replaceChildren()
    id("detail-zone").replaceChildren()
    id("avis-lecture").textContent = ""
    id("fichier-lu").removeAttribute("href")
    documentLu = lecture = zones = courant = index = null
    choisir(selection)
    id("ouvrir-lecteur")?.focus({ preventScroll: true })
  }
  fenetre.showModal()
  ouvrir(doc)
}

fenetre.oncancel = e => {
  if (filtre || epingle) {
    e.preventDefault()
    basculerListe(null)
    fixer(false)
  }
}
id("fermer-lecteur").onclick = () => fenetre.close()
id("page-avant").onclick = () => ouvrirPage(position - 1)
id("page-apres").onclick = () => ouvrirPage(position + 1)
id("zoom-plus").onclick = () => appliquerZoom(zoom + 25)
id("zoom-moins").onclick = () => appliquerZoom(zoom - 25)
id("ajuster").onclick = () => appliquerZoom(100)
id("fixer").onclick = () => fixer(!epingle)
id("toutes-zones").onclick = () => lister("tout")
id("retour-detail").onclick = () => basculerListe(null)

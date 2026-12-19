const libelles = { facture: "Facture", offre: "Offre", autre: "Autre", incertain: "À trier" }

function creer(tag, texte, classe) {
  const element = document.createElement(tag)
  if (texte !== undefined) element.textContent = texte
  if (classe) element.className = classe
  return element
}

export function icone(nom) {
  const ns = "http://www.w3.org/2000/svg"
  const svg = document.createElementNS(ns, "svg")
  const use = document.createElementNS(ns, "use")
  svg.setAttribute("aria-hidden", "true")
  use.setAttribute("href", "#" + nom)
  svg.append(use)
  return svg
}

function action(nom, clic, classe) {
  const bouton = creer("button", nom, classe)
  bouton.onclick = clic
  return bouton
}

function montant(valeur) {
  if (!/^-?\d{1,12}(?:\.\d{1,2})?$/.test(valeur ?? "")) return "—"
  return Number(valeur).toLocaleString("fr-CH", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).replace(",", ".")
}

function date(iso) {
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) ? iso.split("-").reverse().join(".") : iso
}

function etiquette(doc) {
  if (doc.enCours) return creer("span", "En cours", "statut cours")
  if (doc.erreur) return creer("span", "Erreur", "statut echec")
  if (!doc.fiche) return creer("span", "En attente", "statut attente")
  if (doc.fiche.statut === "ok") return creer("span", "OK", "statut ok")
  return creer("span", "À vérifier", "statut alerte")
}

export function ligne(doc, actif, selectionner) {
  const tr = creer("tr", undefined, actif ? "actif" : "")
  const fiche = doc.fiche
  const nature = fiche?.type
  const piece = fiche?.donnees[nature]
  const cellule = creer("td")
  const bouton = action("", selectionner, "nom")
  bouton.setAttribute("aria-pressed", String(actif))
  const titre = creer("span")
  titre.append(creer("strong", doc.fichier.name))
  titre.append(creer("small", piece?.fournisseur || Math.ceil(doc.fichier.size / 1024) + " Ko"))
  bouton.append(icone("piece"), titre)
  cellule.append(bouton)
  const statut = creer("td")
  statut.append(etiquette(doc))
  tr.append(cellule, creer("td", libelles[nature] || "—"), creer("td", montant(piece?.ttc)), statut)
  tr.onclick = e => { if (!bouton.contains(e.target)) selectionner() }
  return tr
}

function champs(titre, paires) {
  const bloc = creer("section", undefined, "champs")
  const liste = creer("dl")
  for (const [cle, valeur] of paires) {
    const absent = valeur == null || valeur === "" || valeur === "—"
    liste.append(creer("dt", cle), creer("dd", absent ? "Absent" : valeur, absent ? "manque" : ""))
  }
  bloc.append(creer("h3", titre), liste)
  return bloc
}

function depliant(titre, contenu, classe) {
  const details = creer("details", undefined, classe)
  const resume = creer("summary", titre)
  details.append(resume)
  details.ontoggle = () => {
    if (!details.open) resume.nextElementSibling?.remove()
    else if (!resume.nextElementSibling) details.append(contenu())
  }
  return details
}

function coordonnees(qr) {
  return depliant("IBAN et référence du QR", () => champs("Coordonnées de paiement", [
    ["IBAN", qr.iban], ["Référence", qr.reference],
  ]), "paiement")
}

function qrLocal(qr) {
  if (!qr) return creer("p", "Aucun QR-facture lisible.", "note")
  const lecture = champs("QR-facture · lecture locale", [
    ["Montant (" + (qr.devise || "—") + ")", montant(qr.montant)],
  ])
  lecture.append(coordonnees(qr))
  return lecture
}

function tableauOffre(lignes) {
  const classeur = creer("section", undefined, "champs")
  const table = creer("table", undefined, "offre")
  const ligne = table.createTHead().insertRow()
  for (const titre of ["Désignation", "Qté", "Prix unitaire (CHF)"]) ligne.append(creer("th", titre))
  const corps = table.createTBody()
  for (const item of lignes) {
    const tr = corps.insertRow()
    tr.append(creer("td", item.designation || "—"), creer("td", item.quantite || "—"),
              creer("td", montant(item.prix)))
  }
  classeur.append(creer("h3", "Lignes de l’offre"), table)
  return classeur
}

function afficherResultat(zone, fiche) {
  const piece = fiche.donnees[fiche.type]
  const score = fiche.confiance == null ? "" : " · confiance " + Math.round(fiche.confiance * 100) + " %"
  const tri = fiche.manuel ? "Type choisi manuellement" : "Tri" + score
  zone.append(creer("p", tri + " · " + libelles[fiche.type], "origine"))
  if (fiche.motif) zone.append(creer("p", fiche.motif, "motif"))
  if (fiche.type === "autre") zone.append(creer("p", "Courrier classé sans extraction supplémentaire."))
  if (!piece) return
  const communs = [["Fournisseur", piece.fournisseur], ["Date", date(piece.date)]]
  if (fiche.type === "facture") {
    const qr = fiche.donnees.qr
    const comparaison = creer("div", undefined, "comparaison")
    for (const [titre, valeur] of [["QR · " + (qr?.devise || "CHF"), qr?.montant], ["TTC · CHF", piece.ttc]]) {
      const colonne = creer("div")
      colonne.append(creer("small", titre), creer("strong", valeur == null ? "Absent" : montant(valeur)))
      comparaison.append(colonne)
    }
    zone.append(comparaison, champs("Facture", [
      ...communs, ["Numéro", piece.numero], ["HT (CHF)", montant(piece.ht)], ["TVA (CHF)", montant(piece.tva)],
    ]))
    if (qr) zone.append(coordonnees(qr))
  } else {
    zone.append(champs("Offre", [...communs, ["Validité", piece.validite]]), tableauOffre(piece.lignes))
  }
}

function afficherManuel(zone, valider, occupe) {
  const choix = creer("select")
  choix.id = "type-manuel"
  const etiquette = creer("label", "Type de document")
  etiquette.htmlFor = choix.id
  choix.append(new Option("Choisir un type", ""))
  for (const type of ["facture", "offre", "autre"]) choix.append(new Option(libelles[type], type))
  const confirmer = action("Valider le type", () => valider(choix.value), "primaire")
  confirmer.disabled = true
  choix.disabled = occupe
  choix.onchange = () => { confirmer.disabled = !choix.value }
  const boite = creer("div", undefined, "manuel")
  boite.append(etiquette, choix, confirmer)
  zone.append(boite)
}

export function afficherFiche(zone, doc, actions, occupe) {
  zone.replaceChildren()
  if (!doc) {
    zone.append(creer("h2", "Fiche du document"), creer("p", "Choisissez une pièce dans la liste."))
    return
  }
  const tete = creer("div", undefined, "fiche-tete")
  const lien = creer("a", "Ouvrir le PDF")
  lien.href = doc.lien
  lien.target = "_blank"
  lien.rel = "noopener noreferrer"
  lien.append(icone("ouvrir"))
  tete.append(etiquette(doc), lien)
  zone.append(tete, creer("h2", doc.fichier.name))
  if (doc.erreur) zone.append(creer("p", doc.erreur, "motif"))
  if (doc.fiche) afficherResultat(zone, doc.fiche)
  const conso = doc.fiche?.consommation
  if (conso?.appels) {
    const total = (conso.jetons_entree || 0) + (conso.jetons_sortie || 0)
    zone.append(creer("p", "Consommation · " + conso.appels + " appel(s) · " + total.toLocaleString("fr-CH")
      + " jetons · " + (conso.cout ? Number(conso.cout).toFixed(6) + " " + conso.devise : "coût non tarifé"), "note conso-fiche"))
  }
  if (doc.enCours) {
    zone.append(creer("p", "Traitement de cette pièce en cours…", "note"))
  } else if (doc.fiche?.type === "incertain") {
    afficherManuel(zone, actions.confirmer, occupe)
  } else if (!doc.fiche && !doc.erreur) {
    zone.append(creer("p", "Consultez le texte et le QR sans envoyer ce document à OpenAI.", "note"))
  }
  const commandes = creer("div", undefined, "commandes")
  if (doc.apercu) {
    if (!doc.fiche?.donnees.qr) zone.append(qrLocal(doc.apercu.qr))
    zone.append(depliant("Texte du PDF", () => creer("pre", doc.apercu.texte || "Aucun texte lisible.")))
  } else {
    commandes.append(action(doc.lecture ? "Lecture…" : "Lire localement", actions.lire))
  }
  if (doc.echecLocal) zone.append(creer("p", doc.echecLocal, "motif"))
  if (!doc.fiche && !doc.enCours) {
    commandes.append(action(doc.erreur ? "Réessayer" : "Traiter ce PDF", actions.traiter))
  }
  commandes.append(action("Retirer", actions.retirer, "discret"))
  for (const bouton of commandes.children) bouton.disabled = occupe || doc.lecture
  zone.append(commandes)
}

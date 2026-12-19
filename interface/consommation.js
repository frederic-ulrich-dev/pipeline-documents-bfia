// Consommation du modèle sur le tableau de bord : jetons et coût, lus dans le journal du serveur
// (GET /api/consommation, voir consommation.py). La page n'envoie rien : elle affiche seulement.

const id = nom => document.getElementById(nom)
const nombre = new Intl.NumberFormat("fr-CH")
const OPERATIONS = { tri: "Tri", extraction: "Extraction" }

function creer(balise, texte, classe) {
  const element = document.createElement(balise)
  if (texte !== undefined) element.textContent = texte
  if (classe) element.className = classe
  return element
}

export function montant(valeur, devise) {
  if (valeur === null || valeur === undefined) return "—"
  return Number(valeur).toFixed(6) + " " + (devise || "")
}

function jetons(lignes, champ) {
  return lignes.reduce((somme, ligne) => somme + (ligne[champ] || 0), 0)
}

function chiffre(titre, valeur, detail) {
  const bloc = creer("div", undefined, "chiffre")
  bloc.append(creer("small", titre), creer("strong", valeur))
  if (detail) bloc.append(creer("small", detail))
  return bloc
}

function afficherBandeau(donnees) {
  const { lignes, total, sans_tarif: sansTarif } = donnees
  const zone = id("conso-chiffres")
  if (!total || !total.appels) {
    zone.replaceChildren(creer("p", "Aucun appel au modèle pour l’instant. Les jetons et le coût s’affichent ici après le premier traitement."))
    id("conso-detail").hidden = true
    return
  }
  const entree = jetons(lignes, "jetons_entree")
  const sortie = jetons(lignes, "jetons_sortie")
  const moyen = total.cout_moyen_document
  zone.replaceChildren(
    chiffre("Documents", nombre.format(total.documents), nombre.format(total.appels) + " appels"),
    chiffre("Jetons", nombre.format(entree + sortie), nombre.format(entree) + " entrée · " + nombre.format(sortie) + " sortie"),
    chiffre("Coût total", montant(total.cout, total.devise)),
    chiffre("Coût moyen", montant(moyen, total.devise), "par document"),
    chiffre("Pour 1000 documents", moyen === null ? "—" : (Number(moyen) * 1000).toFixed(2) + " " + total.devise, "estimation"),
  )
  if (sansTarif) zone.append(creer("p", sansTarif + " appel(s) sans tarif : python consommation.py tarif …", "alerte-conso"))
  id("conso-detail").hidden = false
  remplirDetail(donnees)
}

function remplirDetail({ lignes, total }) {
  const corps = id("conso-lignes")
  corps.replaceChildren(...lignes.map(ligne => {
    const tr = creer("tr")
    for (const valeur of [
      ligne.modele, OPERATIONS[ligne.operation] || ligne.operation,
      nombre.format(ligne.appels) + (ligne.erreurs ? " (" + ligne.erreurs + " err.)" : ""),
      nombre.format(ligne.jetons_entree), nombre.format(ligne.jetons_cache),
      nombre.format(ligne.jetons_ecriture), nombre.format(ligne.jetons_sortie),
      montant(ligne.cout, ligne.devise),
    ]) tr.append(creer("td", valeur))
    return tr
  }))
  id("conso-total").textContent = total.appels + " appels · " + total.documents + " documents · coût "
    + montant(total.cout, total.devise) + " · moyenne " + montant(total.cout_moyen_document, total.devise) + " par document"
}

export async function actualiserConsommation() {
  try {
    const reponse = await fetch("/api/consommation", { mode: "same-origin", redirect: "error" })
    if (!reponse.ok) throw new Error()
    afficherBandeau(await reponse.json())
  } catch {
    id("conso-chiffres").replaceChildren(creer("p", "Consommation indisponible pour le moment."))
    id("conso-detail").hidden = true
  }
}

id("conso-detail").onclick = () => id("fenetre-conso").showModal()
id("conso-actualiser").onclick = () => actualiserConsommation()
window.addEventListener("consommation", () => actualiserConsommation())
window.addEventListener("focus", () => actualiserConsommation())
actualiserConsommation()

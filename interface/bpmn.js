import { icone } from "./fiche.js"

function creer(tag, classe, texte) {
  const element = document.createElement(tag)
  if (classe) element.className = classe
  if (texte) element.textContent = texte
  return element
}

function liaison() {
  const fleche = creer("div", "liaison")
  fleche.setAttribute("aria-hidden", "true")
  return fleche
}

function numero(element, etape) {
  if (etape.numero) {
    element.dataset.numero = etape.numero
    element.append(creer("span", "numero", String(etape.numero).padStart(2, "0")))
  }
  return element
}

function evenement(etape) {
  const { nom, suite } = etape
  const borne = numero(creer("div", "borne"), etape)
  const cercle = creer("i", suite ? "rond fin-flux" : "rond")
  cercle.setAttribute("aria-hidden", "true")
  const libelle = creer("span", "", nom)
  if (suite) libelle.append(creer("small", "", suite))
  borne.append(cercle, libelle)
  return borne
}

function porte(etape = {}) {
  const cadre = numero(creer("div", "porte"), etape)
  const losange = creer("i", "losange")
  losange.setAttribute("aria-hidden", "true")
  if (etape.question) cadre.append(creer("span", "", etape.question))
  else cadre.append(creer("span", "hors-vue", "Reprise du chemin commun"))
  cadre.append(losange)
  return cadre
}

const acteurs = {
  humaine: ["Réception", "personne"],
  automatique: ["Logiciel", "machine"],
  ia: ["Modèle IA", "modele"],
}

export function responsable(tache) {
  const [nom, symbole] = acteurs[tache.role]
  const role = creer("span", "responsable " + tache.role, nom)
  role.prepend(icone(symbole))
  return role
}

function activite(tache, ouvrir) {
  const bouton = numero(creer("button", "tache " + tache.role), tache)
  bouton.type = "button"
  bouton.setAttribute("aria-haspopup", "dialog")
  bouton.append(responsable(tache), creer("strong", "", tache.nom))
  if (tache.role !== "humaine" && tache.acteur !== "Logiciel") bouton.append(creer("small", "", tache.acteur))
  bouton.onclick = () => ouvrir(tache)
  return bouton
}

function noeud(etape, ouvrir) {
  if (!etape.branches) return activite(etape, ouvrir)
  const bloc = creer("div", "embranchement")
  const voies = creer("div", "voies")
  for (const [condition, taches] of Object.entries(etape.branches)) {
    const voie = creer("div", "voie")
    voie.append(creer("b", "condition", condition))
    for (const tache of taches) voie.append(liaison(), noeud(tache, ouvrir))
    voie.append(creer("div", "raccord"))
    voies.append(voie)
  }
  bloc.append(porte(etape), voies, liaison(), porte())
  return bloc
}

function resultats() {
  const sortie = creer("div", "sortie")
  const issues = creer("div", "voies")
  for (const [label, statut, suite] of [["Non", "OK", "Sans reprise"], ["Oui", "À vérifier", "Par la réception"]]) {
    const voie = creer("div", "voie")
    voie.append(creer("b", "condition", label), liaison(), evenement({ nom: statut, suite }))
    issues.append(voie)
  }
  sortie.append(porte({ question: "Anomalie ?" }), issues)
  return sortie
}

function liste(etapes) {
  const groupe = creer("ol", "transcription")
  for (const etape of etapes) {
    const ligne = creer("li")
    if (etape.numero) ligne.value = etape.numero
    if (etape.branches) {
      if (etape.role) ligne.append(responsable(etape))
      ligne.append(creer("strong", "", etape.question))
      for (const [condition, taches] of Object.entries(etape.branches)) {
        const suite = creer("div", "alternative")
        suite.append(creer("b", "", condition), taches.length ? liste(taches) : " Passer directement à la suite.")
        ligne.append(suite)
      }
    } else {
      const titre = etape.role === "humaine" || etape.acteur === "Logiciel"
        ? etape.nom : etape.nom + " · " + etape.acteur
      ligne.append(responsable(etape), creer("strong", "", titre),
        creer("p", "", etape.geste), creer("p", "passage", etape.avant + " → " + etape.apres))
      if (etape.source) ligne.append(creer("code", "", etape.source))
    }
    groupe.append(ligne)
  }
  return groupe
}

export function afficherProcessus(zone, processus, format, ouvrir) {
  if (format === "texte") {
    const debut = processus.depart ? "1. PDF reçu" : processus.debut
    const fin = processus.fin?.numero ? processus.fin.numero + ". " + processus.fin.nom : processus.fin?.nom
    zone.replaceChildren(creer("p", "intro", "Début du parcours · " + debut), liste(processus.detail),
      creer("strong", "fin-texte", fin || "Fin du traitement"),
      creer("p", "conclusion", "La réception retrouve les alertes dans la fiche et les compare au PDF avant de prendre une décision."))
    return
  }
  const branches = processus[format].some(etape => etape.branches)
  const dessin = creer("div", "trajet " + (format === "simple" && branches ? "vertical" : format))
  const complet = format === "detail" && processus.reperes
  dessin.append(evenement(complet ? processus.depart : { nom: processus.debut }))
  for (const etape of processus[format]) {
    dessin.append(liaison(), noeud(etape, ouvrir))
  }
  const fin = complet || !processus.reperes ? processus.fin : null
  dessin.append(liaison(), fin ? evenement(fin) : resultats())
  zone.replaceChildren(dessin)
}

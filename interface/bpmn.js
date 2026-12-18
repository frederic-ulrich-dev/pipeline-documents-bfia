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

function evenement(nom, suite = "") {
  const borne = creer("div", "borne")
  const cercle = creer("i", suite ? "rond fin-flux" : "rond")
  cercle.setAttribute("aria-hidden", "true")
  const libelle = creer("span", "", nom)
  if (suite) libelle.append(creer("small", "", suite))
  borne.append(cercle, libelle)
  return borne
}

function porte(question) {
  const cadre = creer("div", "porte")
  const losange = creer("i", "losange")
  losange.setAttribute("aria-hidden", "true")
  if (question) cadre.append(creer("span", "", question))
  else cadre.append(creer("span", "hors-vue", "Reprise du chemin commun"))
  cadre.append(losange)
  return cadre
}

function responsable(tache) {
  const role = creer("span", "responsable", tache.humaine ? tache.acteur : "Automatique")
  role.prepend(icone(tache.humaine ? "personne" : "machine"))
  return role
}

function activite(tache, ouvrir) {
  const bouton = creer("button", tache.humaine ? "tache humaine" : "tache automatique")
  bouton.type = "button"
  bouton.setAttribute("aria-haspopup", "dialog")
  bouton.append(responsable(tache), creer("strong", "", tache.nom))
  if (!tache.humaine) bouton.append(creer("small", "", tache.acteur))
  bouton.onclick = () => ouvrir(tache)
  return bouton
}

function embranchement(etape, ouvrir) {
  const bloc = creer("div", "embranchement")
  const voies = creer("div", "voies")
  for (const [condition, taches] of Object.entries(etape.branches)) {
    const voie = creer("div", "voie")
    voie.append(creer("b", "condition", condition))
    for (const tache of taches) voie.append(liaison(), activite(tache, ouvrir))
    voie.append(creer("div", "raccord"))
    voies.append(voie)
  }
  bloc.append(porte(etape.question), voies, liaison(), porte())
  return bloc
}

function resultats() {
  const sortie = creer("div", "sortie")
  const issues = creer("div", "voies")
  for (const [label, statut, suite] of [["Non", "OK", "Sans reprise"], ["Oui", "À vérifier", "Par la réception"]]) {
    const voie = creer("div", "voie")
    voie.append(creer("b", "condition", label), liaison(), evenement(statut, suite))
    issues.append(voie)
  }
  sortie.append(porte("Anomalie ?"), issues)
  return sortie
}

function liste(etapes) {
  const groupe = creer("ol", "transcription")
  for (const etape of etapes) {
    const ligne = creer("li")
    if (etape.branches) {
      ligne.append(creer("strong", "", etape.question))
      for (const [condition, taches] of Object.entries(etape.branches)) {
        const suite = creer("div", "alternative")
        suite.append(creer("b", "", condition), taches.length ? liste(taches) : " Passer directement à la suite.")
        ligne.append(suite)
      }
    } else {
      ligne.className = etape.humaine ? "humaine" : "automatique"
      const titre = etape.humaine ? etape.nom : etape.nom + " · " + etape.acteur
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
    zone.replaceChildren(creer("p", "intro", "Début du parcours · " + processus.debut), liste(processus.detail),
      creer("p", "conclusion", "Si un contrôle échoue, la réception examine l’alerte et reprend le PDF. Sinon, la fiche est classée OK. Aucun paiement ne part de l’application."))
    return
  }
  const dessin = creer("div", "trajet " + format)
  dessin.append(evenement(processus.debut))
  for (const etape of processus[format]) {
    dessin.append(liaison(), etape.branches ? embranchement(etape, ouvrir) : activite(etape, ouvrir))
  }
  dessin.append(liaison(), resultats())
  zone.replaceChildren(dessin)
}

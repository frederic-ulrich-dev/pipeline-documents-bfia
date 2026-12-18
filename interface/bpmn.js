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

function evenement(nom, fin = false) {
  const borne = creer("div", "borne")
  const cercle = creer("i", fin ? "rond fin-flux" : "rond")
  cercle.setAttribute("aria-hidden", "true")
  borne.append(cercle, creer("span", "", nom))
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

function activite(tache, ouvrir) {
  const bouton = creer("button", "tache")
  bouton.type = "button"
  bouton.setAttribute("aria-haspopup", "dialog")
  bouton.append(creer("span", "", tache.acteur), creer("strong", "", tache.nom))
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
  for (const [label, statut] of [["Non", "OK"], ["Oui", "À vérifier"]]) {
    const voie = creer("div", "voie")
    voie.append(creer("b", "condition", label), liaison(), evenement(statut, true))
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
        suite.append(creer("b", "", condition), liste(taches))
        ligne.append(suite)
      }
    } else {
      ligne.append(creer("strong", "", etape.nom + " · " + etape.acteur),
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
      creer("p", "conclusion", "Fin du parcours. Si un contrôle échoue, la fiche est à vérifier. Sinon, elle est classée OK."))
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

const dessins = {
  projeter: "M2 4h20v13H2z M12 17v4 M7 22l5-3 5 3 M10 8l5 3-5 3z",
  navigateur: "M2 4h20v16H2z M2 9h20 M6 6.5h.1m3 0h.1 M7 13h6m-6 3h10",
  serveur: "M3 3h18v7H3z M3 14h18v7H3z M6 6.5h.1m3 0h.1M6 17.5h.1m3 0h.1",
  code: "M7 6l-6 6 6 6 M17 6l6 6-6 6 M14 3l-4 18",
  base: "M3 6a9 3.5 0 0 0 18 0a9 3.5 0 0 0-18 0v12a9 3.5 0 0 0 18 0V6 M3 12a9 3.5 0 0 0 18 0",
  humain: "M8 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M4 21v-2a8 5 0 0 1 16 0v2",
  avant: "M3 12h18m-7-7 7 7-7 7",
  apres: "M21 12H3m7-7-7 7 7 7",
  plein: "M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6",
  sortir: "M9 3v6H3m18 0h-6V3M3 15h6v6m6 0v-6h6",
  fermer: "M5 5l14 14M5 19 19 5",
  notes: "M3 4h18v13H9l-5 4v-4H3z M7 9h10M7 13h6",
}

function signe(nom) {
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${dessins[nom]}"/></svg>`
}

export function diapositives({ total, qr, francs, lotsParalleles }) {
  const ecart = francs(Math.abs(total - qr))
  const lot = lotsParalleles
    ? "Un lot peut contenir jusqu’à 200 PDF dans la limite de 24 Mo. Le navigateur traite les pièces deux à la fois, avec une requête par PDF."
    : "Chaque PDF fait l’objet d’une requête séparée. La réception retrouve une fiche par document."
  return [
    {
      nom: "Réception",
      titre: "Huit PDF à la réception",
      note: "Nous sommes à la réception de l’hôtel à Champéry. Dans ce lot, la menuiserie a envoyé une facture avec deux montants différents. Comment trouver l’écart avant de payer ?",
      corps: `<div class="lot-projete">
        <p>L’hôtel veut trier son courrier et repérer les erreurs avant de payer.</p>
        <div class="decompte"><span><b>5</b> factures</span><span><b>2</b> offres</span><span><b>1</b> invitation</span></div>
        <p class="fil-conducteur">Suivons la facture 05 de la menuiserie.</p>
      </div>`,
    },
    {
      nom: "Architecture",
      titre: "Que se passe-t-il quand on clique sur « Traiter » ?",
      note: "Le schéma présente le backend FastAPI de serveur.py. L’autre serveur, app.py, utilise la bibliothèque standard de Python et expose les mêmes routes. " + lot,
      corps: `<p>Le navigateur envoie le PDF au <strong>backend</strong>, la partie de l’application qui travaille côté serveur.</p>
        <div class="plan-serveur">
          <div>${signe("navigateur")}<h3>Navigateur</h3><b>HTML, CSS et JavaScript</b><p>La réception choisit un PDF et lance le traitement.</p></div>
          <span><code>POST</code>${signe("avant")}<code>/api/traiter</code></span>
          <div>${signe("serveur")}<h3>Serveur local</h3><b>Uvicorn et FastAPI</b><p>Uvicorn reçoit la demande. FastAPI la dirige vers la fonction qui vérifie le fichier.</p></div>
          <span><code>PDF</code>${signe("avant")}</span>
          <div>${signe("code")}<h3>Traitement</h3><b>Python 3.12 · pipeline.py</b><p>Python coordonne la lecture, le tri et les contrôles du document.</p></div>
        </div>
        <div class="retour-fiche">${signe("apres")}<span>Le serveur renvoie une <strong>fiche JSON</strong>. Le navigateur l’affiche dans le tableau.</span></div>`,
    },
    {
      nom: "Lecture",
      titre: "Un modèle, deux questions",
      note: "Dans modele.py, Decisions et Responses sont deux façons d’interroger GPT-6 Luna. Le score mesure la confiance dans le classement. Le schéma JSON fixe les champs attendus. Pour une offre, on demande aussi la validité, les quantités et les prix.",
      corps: `<p>Avec une clé, Python interroge <strong>gpt-6-luna</strong> chez OpenAI. Sur la facture 05, les deux appels ont des rôles différents.</p>
        <div class="flux-modele">
          <div><small>Entrée</small><b>Texte du PDF</b></div>${signe("avant")}
          <div class="operation"><small>01 · Decisions</small><b>Quel type de document ?</b></div>${signe("avant")}
          <div><small>Choix et confiance</small><b>Facture</b></div>
          <div><small>Entrée</small><b>PDF original</b></div>${signe("avant")}
          <div class="operation"><small>02 · Responses</small><b>Quels champs relever ?</b></div>${signe("avant")}
          <div><small>Champs au format JSON</small><b>Fournisseur, date, numéro, HT, TVA et TTC</b></div>
        </div>
        <p class="decision"><strong>La réception trie à la main</strong> si le texte manque, si le type est incertain ou si la confiance reste sous 80 %. Une fois le type confirmé, Python reprend sans refaire le tri.</p>`,
    },
    {
      nom: "Contrôle",
      titre: "Deux montants pour une facture",
      note: "Dans lecture.py, le décodeur lit le montant du QR indépendamment du modèle. Dans controle.py, un seul centime d’écart avec le TTC déclenche une alerte. La tolérance de deux centimes concerne uniquement l’addition du hors taxe et de la TVA.",
      corps: `<p>Menuiserie Berthoud &amp; Fils SA · Facture MB-1207</p>
        <div class="comparateur">
          <div class="origines">
            <div><small>Total TTC imprimé</small><b>${francs(total)}</b><p>Responses lit le total dans le corps de la facture.</p></div>
            <div><small>Montant du QR suisse</small><b>${francs(qr)}</b><p>En local, pypdfium2 dessine la page et zxing-cpp décode le QR.</p></div>
          </div>
          <div class="ecart-projete"><small>Écart · À vérifier</small><b>${ecart}</b>
            <p>Python compare les deux montants au centime près avec <strong>Decimal</strong>.</p></div>
        </div>
        <p class="decision">La réception demande au fournisseur quel montant est correct. <strong>L’application ne déclenche aucun paiement.</strong></p>`,
    },
    {
      nom: "Bilan",
      titre: "Une fiche par PDF. Deux QR à revoir.",
      note: "Dans notre lot, la facture 04 n’a pas de montant dans le QR et le 05 présente un écart. Ces deux alertes portent sur le QR uniquement. Pour mesurer le gain de temps, on compare le temps de travail de la réception sur les mêmes huit PDF avec et sans assistance.",
      corps: `<p>La réception évite de recopier les montants et concentre sa relecture sur les écarts.</p>
        <div class="lots-fin">
          <div>${signe("humain")}<div><h3>À la réception</h3><p><strong>04 · Électricité</strong> · Le QR ne précise aucun montant.<br><strong>05 · Menuiserie</strong> · Le QR indique ${ecart} de moins que le TTC.</p></div></div>
          <div>${signe("navigateur")}<div><h3>Dans le navigateur</h3><p><strong>IndexedDB</strong> conserve les PDF et les fiches de la séance. Une actualisation du même onglet les retrouve. La clé collée est oubliée.</p></div></div>
          <div>${signe("base")}<div><h3>Sur le serveur</h3><p><strong>SQLite</strong> enregistre les appels au modèle, leur durée et les jetons consommés. Un tarif renseigné permet de calculer le coût.</p></div></div>
        </div>
        <p class="decision"><strong>Sans clé</strong>, la lecture du texte et du QR via <code>/api/apercu</code> reste locale. Le tri et l’extraction par le modèle peuvent être facturés.</p>`,
    },
  ]
}

export function positionClavier(touche, index, nombre) {
  if (touche === "Home") return 0
  if (touche === "End") return nombre - 1
  if (["ArrowRight", "PageDown"].includes(touche)) return Math.min(index + 1, nombre - 1)
  if (["ArrowLeft", "PageUp"].includes(touche)) return Math.max(index - 1, 0)
  return null
}

export function installerPresentation(guide, exemple) {
  const vues = diapositives(exemple)
  const lancer = document.createElement("button")
  lancer.id = "presenter"
  lancer.className = "primaire"
  lancer.setAttribute("aria-haspopup", "dialog")
  lancer.innerHTML = `${signe("projeter")}Présentation · 2 min`
  guide.querySelector(".ligne-guide").append(lancer)

  const ecran = document.createElement("dialog")
  ecran.id = "presentation"
  ecran.setAttribute("aria-label", "Le traitement des PDF aux Mélèzes")
  ecran.innerHTML = `<div class="haut-projection">
      <div><img alt="" src="/sapin.svg" width="36" height="36">Les Mélèzes</div>
      <button class="discret" data-notes aria-pressed="false" aria-label="Notes" title="Notes">${signe("notes")}<span>Notes</span></button>
      <button class="discret" data-plein hidden></button>
      <button class="discret" data-fin aria-label="Retour au parcours" title="Retour au parcours"><span>Le parcours</span>${signe("fermer")}</button>
    </div>
    <div class="pages-projetees" tabindex="0" aria-label="Diapositive">
      ${vues.map((vue, i) => `<section hidden>
        <div class="chapitre">0${i + 1} / 0${vues.length} <i></i> ${vue.nom}</div>
        <h2>${vue.titre}</h2>${vue.corps}
        <aside hidden><b>À dire</b> ${vue.note}</aside>
      </section>`).join("")}
    </div>
    <nav class="bas-projection" aria-label="Diaporama">
      <button data-recul aria-label="Précédent">${signe("apres")}<span>Précédent</span></button>
      <div>${vues.map((vue, i) => `<button class="discret" aria-label="${i + 1} · ${vue.nom}"><span>${vue.nom}</span></button>`).join("")}</div>
      <button class="primaire" data-suite autofocus><span></span>${signe("avant")}</button>
    </nav>
    <span class="hors-vue" role="status"></span>`
  document.body.append(ecran)
  const chercher = cible => ecran.querySelector(cible)
  const pages = chercher(".pages-projetees")
  const sections = [...pages.querySelectorAll("section")]
  const onglets = [...ecran.querySelectorAll("nav div button")]
  const precedent = chercher("[data-recul]")
  const suivant = chercher("[data-suite]")
  const notes = chercher("[data-notes]")
  const plein = chercher("[data-plein]")
  let index = 0
  let quitterPleinEcran = false

  function montrer(position) {
    index = position
    sections.forEach((section, i) => {
      section.hidden = i !== index
      onglets[i].setAttribute("aria-current", i === index ? "step" : "false")
    })
    if (!index && document.activeElement === precedent) suivant.focus({ preventScroll: true })
    precedent.disabled = index === 0
    suivant.querySelector("span").textContent = index === vues.length - 1 ? "Terminer" : "Suivant"
    chercher("[role=status]").textContent = `${index + 1} sur ${vues.length}. ${vues[index].titre}`
    pages.scrollTop = notes.getAttribute("aria-pressed") === "true" ? pages.scrollHeight : 0
  }

  function afficherNotes(visible) {
    notes.setAttribute("aria-pressed", String(visible))
    for (const note of pages.querySelectorAll("aside")) note.hidden = !visible
    pages.scrollTop = visible ? pages.scrollHeight : 0
  }

  function ouvrir() {
    if (ecran.open || document.querySelector("dialog[open]:not(#aide)")) return
    if (!guide.open) guide.showModal()
    afficherNotes(false)
    montrer(0)
    ecran.showModal()
  }

  function synchroniser() {
    const actif = Boolean(document.fullscreenElement)
    if (!actif) quitterPleinEcran = false
    const libelle = actif ? "Quitter le plein écran" : "Plein écran"
    plein.hidden = !document.fullscreenEnabled && !actif
    plein.setAttribute("aria-label", libelle)
    plein.title = libelle
    plein.innerHTML = `${signe(actif ? "sortir" : "plein")}<span>${libelle}</span>`
  }

  plein.onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else {
        await document.documentElement.requestFullscreen()
        quitterPleinEcran = true
      }
    } catch {
      window.alert("Le navigateur a refusé le plein écran. Sur Windows, essayez F11.")
    }
  }
  document.addEventListener("fullscreenchange", synchroniser)
  synchroniser()
  lancer.onclick = ouvrir
  notes.onclick = () => afficherNotes(notes.getAttribute("aria-pressed") !== "true")
  chercher("[data-fin]").onclick = () => ecran.close()
  onglets.forEach((bouton, i) => bouton.onclick = () => montrer(i))
  precedent.onclick = () => montrer(index - 1)
  suivant.onclick = () => index === vues.length - 1 ? ecran.close() : montrer(index + 1)
  ecran.onkeydown = evenement => {
    if (evenement.ctrlKey || evenement.metaKey || evenement.altKey) return
    const cible = positionClavier(evenement.key, index, vues.length)
    if (cible === null) return
    evenement.preventDefault()
    montrer(cible)
  }
  ecran.onclose = () => {
    if (quitterPleinEcran && document.fullscreenElement) document.exitFullscreen().catch(synchroniser)
    if (location.hash === "#presentation") history.replaceState(null, "", "#parcours")
    if (guide.open) lancer.focus({ preventScroll: true })
  }
  function suivreLien() {
    if (location.hash === "#presentation") ouvrir()
    else if (ecran.open) ecran.close()
  }
  window.addEventListener("hashchange", suivreLien)
  suivreLien()
}

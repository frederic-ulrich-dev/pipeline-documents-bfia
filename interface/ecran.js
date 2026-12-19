import { creer, icone } from "./fiche.js"

const boutons = document.querySelectorAll(".plein-ecran")

function synchroniser() {
  const actif = Boolean(document.fullscreenElement)
  const libelle = actif ? "Quitter le plein écran" : "Plein écran"
  for (const bouton of boutons) {
    bouton.setAttribute("aria-label", libelle)
    bouton.title = libelle
    bouton.replaceChildren(icone(actif ? "retrecir" : "agrandir"), creer("span", libelle))
    bouton.hidden = !document.fullscreenEnabled && !actif
  }
}

async function basculer() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  } catch {
    window.alert("Le navigateur bloque le changement d’affichage. Sur Windows, essayez la touche F11.")
  }
}

for (const bouton of boutons) bouton.onclick = basculer
document.addEventListener("fullscreenchange", synchroniser)
synchroniser()

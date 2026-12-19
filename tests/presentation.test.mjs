import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"
import { diapositives, positionClavier } from "../interface/presentation.js"

const lire = nom => readFileSync(new URL("../" + nom, import.meta.url), "utf8")
const exemple = { total: 295435, qr: 293265, francs: n => (n / 100).toFixed(2) + " CHF" }

test("Les cinq vues expliquent le traitement réellement configuré et les limites du tri", () => {
  const vues = diapositives(exemple)
  assert.equal(vues.length, 5)
  const contenu = vues.map(v => v.corps).join(" ")
  const modele = lire("modele.py").match(/MODELE = "([^"]+)"/)[1]
  const seuil = Number(lire("modele.py").match(/SEUIL_TRI = ([\d.]+)/)[1]) * 100
  for (const terme of ["JavaScript", "FastAPI", "Uvicorn", "Python", "pypdfium2", "zxing-cpp", "Decimal",
    "Decisions", "Responses", modele, seuil + " %", "IndexedDB", "SQLite", "à la main"]) {
    assert.ok(contenu.includes(terme), terme)
  }
  const routes = lire("app.py").match(/^ROUTES_LIMITEES = \{([^}]+)\}/m)[1]
  const serveur = lire("serveur.py")
  assert.ok(serveur.includes("for route in ROUTES_LIMITEES"))
  for (const route of ["/api/traiter", "/api/apercu"]) {
    assert.ok(routes.includes(route), route)
    assert.ok(contenu.includes(route))
  }
  assert.ok(vues.every(v => v.titre && v.note && v.nom))
})

test("Les notes distinguent les deux serveurs et les versions du traitement des lots", () => {
  const avant = diapositives(exemple)[1].note
  const actuelle = diapositives({ ...exemple, lotsParalleles: true })[1].note
  assert.ok(avant.includes("serveur.py") && avant.includes("app.py"))
  assert.ok(!avant.includes("200 PDF"))
  assert.ok(actuelle.includes("200 PDF") && actuelle.includes("deux à la fois"))
})

test("Les montants projetés viennent du cas d’origine et l’écart se calcule en centimes", () => {
  const controle = modifications => diapositives({ ...exemple, ...modifications })[3].corps
  for (const montant of ["2954.35", "2932.65", "21.70"]) assert.ok(controle({}).includes(montant + " CHF"))
  assert.ok(controle({ qr: exemple.total + 1 }).includes("0.01 CHF"))
})

test("Les flèches et les touches de la télécommande respectent les bornes", () => {
  for (const touche of ["ArrowLeft", "PageUp"]) {
    assert.equal(positionClavier(touche, 2, 5), 1)
    assert.equal(positionClavier(touche, 0, 5), 0)
  }
  for (const touche of ["ArrowRight", "PageDown"]) {
    assert.equal(positionClavier(touche, 3, 5), 4)
    assert.equal(positionClavier(touche, 4, 5), 4)
  }
  assert.equal(positionClavier("Home", 2, 5), 0)
  assert.equal(positionClavier("End", 2, 5), 4)
  for (const touche of ["Escape", "Tab", "Enter"]) assert.equal(positionClavier(touche, 1, 5), null)
})

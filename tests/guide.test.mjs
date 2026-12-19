import assert from "node:assert/strict"
import test from "node:test"
import * as guide from "../interface/processus.js"

const versions = ["manuel", "logiciel", "assiste"]

function parcourir(etapes) {
  return etapes.flatMap(etape => [etape, ...Object.values(etape.branches || {}).flatMap(parcourir)])
}

test("Les trois parcours comportent les mêmes 17 repères et quatre décisions", () => {
  for (const nom of versions) {
    const scenario = guide.processus[nom]
    assert.equal(scenario.fin.nom, "Fiche au tableau")
    const etapes = parcourir(scenario.detail)
    const numeros = [scenario.depart, ...etapes, scenario.fin].map(e => e.numero)
    assert.deepEqual(numeros.sort((a, b) => a - b), Array.from({ length: 17 }, (_, i) => i + 1))
    assert.deepEqual(etapes.filter(e => e.branches).map(e => e.numero), [4, 6, 7, 13])
    const r = scenario.reperes
    assert.deepEqual(r[4].branches.Non.map(t => t.numero), [5])
    assert.deepEqual(r[6].branches.Oui.map(t => t.numero), [10, 11])
    assert.equal(r[6].branches.Non[0].numero, 7)
    assert.equal(r[7].branches.Oui[0].numero, 9)
    assert.equal(r[7].branches.Non[0].numero, 8)
    assert.equal(r[13].branches.Non[0].numero, 14)
    assert.equal(r[13].branches.Oui[0].numero, 15)
    assert.deepEqual(scenario.detail.slice(-3).map(e => e.numero), [12, 13, 16])
  }
})

test("Le logiciel garde le QR et les contrôles, le modèle prend le tri et la lecture", () => {
  const roles = numero => versions.map(n => guide.processus[n].reperes[numero].role)
  for (const n of [3, 8, 9, 11]) assert.deepEqual(roles(n), ["humaine", "humaine", "ia"])
  for (const n of [2, 10, 12, 14, 15, 16]) assert.deepEqual(roles(n), ["humaine", "automatique", "automatique"])
  assert.deepEqual(roles(5), ["humaine", "humaine", "humaine"])
})

test("Le schéma technique distingue lecture locale et enrichissement mesuré", () => {
  for (const format of ["simple", "detail"]) {
    const etapes = guide.processus.technique[format]
    const choix = etapes.find(e => e.question === "Enrichir avec le modèle ?")
    assert.ok(choix)
    const locale = parcourir(etapes.slice(0, etapes.indexOf(choix)).concat(choix.branches.Non))
    assert.equal(locale.filter(e => e.role === "ia").length, 0)
    assert.ok(locale.some(e => e.source?.includes("couverture.py")))
    const assistee = parcourir(choix.branches.Oui)
    assert.deepEqual(assistee.filter(e => e.role === "ia").map(e => e.acteur), ["Decisions", "Responses"])
    assert.ok(assistee.some(e => e.source?.includes("consommation.py")))
    assert.equal(guide.processus.technique.fin.nom, "Fiche au tableau")
  }
})

test("Temps actif par lot, y compris zéro, surcoût et chiffres décimaux", () => {
  const ecarts = guide.ecartsDeTemps
  assert.deepEqual(ecarts("24", "16", "5"), [8, 11, 19])
  assert.deepEqual(ecarts("0", "0", "1,50"), [0, -1.5, -1.5])
  assert.deepEqual(ecarts("0,3", "0.20", "0.10"), [0.1, 0.1, 0.2])
  assert.deepEqual(ecarts("8", "", "4"), [null, null, 4])
  for (const v of ["-1", "1e3", "abc", "1.999"]) assert.throws(() => ecarts("1", v, "0"), RangeError)
})

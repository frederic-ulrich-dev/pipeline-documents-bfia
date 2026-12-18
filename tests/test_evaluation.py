import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import evaluation
from evaluation import (A_REMPLIR, ReferenceInvalide, a_remplir, bilan, bilan_stabilite,
                        charger_references, comparer, empreinte, juste, plan)


# Références d'essai : elles ne remplacent pas celles relevées à la main dans references/.
REFERENCES = {
    "stabilite": "05.pdf",
    "documents": {
        "05.pdf": {
            "empreinte": "a" * 64, "type": "facture", "statut": "à vérifier",
            "qr": {"montant": "2932.65"},
            "facture": {"fournisseur": "Menuiserie Berthoud & Fils SA", "date": "2026-12-07",
                        "numero": "MB-1207", "ht": "2733.00", "tva": "221.37", "ttc": "2954.35"},
        },
        "06.pdf": {
            "empreinte": "b" * 64, "type": "offre", "statut": "ok",
            "offre": {"fournisseur": "Équipements Pro-Cuisine SA", "date": "2026-12-02",
                      "validite": ["2027-01-31", "31.01.2027"],
                      "lignes": [{"designation": "Lave-vaisselle", "quantite": "1", "prix": "8900.00"},
                                 {"designation": "Reprise de l’ancienne machine", "quantite": "1",
                                  "prix": "-400.00"}]},
        },
    },
}


def fiche_05(**champs):
    facture = {"fournisseur": "Menuiserie Berthoud & Fils SA", "date": "2026-12-07", "numero": "MB-1207",
               "ht": "2733.00", "tva": "221.37", "ttc": "2954.35"} | champs
    return {"fichier": "05.pdf", "type": "facture", "statut": "à vérifier", "motif": "Écart de 21.70 CHF",
            "confiance": 0.95, "manuel": False,
            "donnees": {"qr": {"montant": "2932.65", "devise": "CHF", "iban": "CH00", "reference": "R"},
                        "facture": facture}}


def fiche_06(lignes=None):
    lignes = lignes if lignes is not None else [
        {"designation": "lave-vaisselle", "quantite": "1.00", "prix": "8900"},
        {"designation": "Reprise de l'ancienne  machine", "quantite": "1", "prix": "-400.00"}]
    return {"fichier": "06.pdf", "type": "offre", "statut": "ok", "motif": "", "confiance": 0.9,
            "manuel": False, "donnees": {"offre": {"fournisseur": "Équipements Pro-Cuisine SA",
                                                   "date": "2026-12-02", "validite": "31.01.2027",
                                                   "lignes": lignes}}}


def par_champ(resultat):
    return {ligne["champ"]: ligne for ligne in resultat["champs"]}


class NormalisationTest(unittest.TestCase):
    def test_montants_en_decimal(self):
        self.assertTrue(juste("2954.35", "2954.350", "montant"))
        self.assertTrue(juste("-400.00", "-400", "montant"))
        self.assertFalse(juste("2954.35", "2932.65", "montant"))
        self.assertFalse(juste("2954.35", "2'954.35", "montant"))

    def test_textes_sans_majuscules_ni_espaces_ni_apostrophes(self):
        self.assertTrue(juste("Reprise de l’ancienne machine", " reprise de l'ancienne   MACHINE ", "texte"))
        self.assertFalse(juste("MB-1207", "MB-1208", "texte"))

    def test_absent_distinct_de_vide_et_reponses_acceptees(self):
        self.assertTrue(juste(None, None, "texte"))
        self.assertFalse(juste(None, "inventé", "texte"))
        self.assertFalse(juste("2954.35", None, "montant"))
        self.assertTrue(juste(["2027-01-31", "31.01.2027"], "31.01.2027", "texte"))
        self.assertFalse(juste("1", 1, "nombre"))


class JustesseTest(unittest.TestCase):
    def test_05_fidele_complet_malgre_l_ecart(self):
        resultat = comparer(REFERENCES["documents"]["05.pdf"], fiche_05())
        self.assertTrue(all(ligne["juste"] for ligne in resultat["champs"]), resultat)
        champs = par_champ(resultat)
        self.assertEqual(champs["qr.montant"]["obtenu"], "2932.65")
        self.assertEqual(champs["facture.ttc"]["obtenu"], "2954.35")
        self.assertEqual(champs["statut"]["obtenu"], "à vérifier")

    def test_05_qui_recopie_le_qr_au_ttc_est_faux(self):
        fiche = fiche_05(ttc="2932.65")
        fiche["statut"] = "ok"
        champs = par_champ(comparer(REFERENCES["documents"]["05.pdf"], fiche))
        self.assertFalse(champs["facture.ttc"]["juste"])
        self.assertFalse(champs["statut"]["juste"])
        self.assertTrue(champs["qr.montant"]["juste"])

    def test_offre_lignes_comparees_une_par_une(self):
        reference = REFERENCES["documents"]["06.pdf"]
        self.assertTrue(all(l["juste"] for l in comparer(reference, fiche_06())["champs"]))
        manque = comparer(reference, fiche_06([{"designation": "Lave-vaisselle", "quantite": "1",
                                                "prix": "8900.00"}]))
        champs = par_champ(manque)
        self.assertFalse(champs["offre.lignes[2].prix"]["juste"])
        self.assertIsNone(champs["offre.lignes[2].prix"]["obtenu"])
        self.assertEqual((champs["offre.nombre_lignes"]["attendu"], champs["offre.nombre_lignes"]["obtenu"]),
                         ("2", "1"))
        self.assertFalse(champs["offre.nombre_lignes"]["juste"])

    def test_erreur_ou_mauvais_type_compte_faux_sans_planter(self):
        reference = REFERENCES["documents"]["05.pdf"]
        for fiche in ({"erreur": "Extraction refusée"}, {"type": "incertain", "donnees": {}},
                      {"type": "facture", "donnees": {"facture": {"ttc": 2954.35}}}, None, "texte"):
            resultat = comparer(reference, fiche)
            self.assertTrue(any(not ligne["juste"] for ligne in resultat["champs"]))
        self.assertEqual(comparer(reference, {"erreur": "Extraction refusée"})["erreur"], "Extraction refusée")

    def test_scores_par_champ_sur_les_documents_concernes(self):
        resultat = bilan_justesse_essai({"05.pdf": fiche_05(ttc="2932.65"), "06.pdf": fiche_06()})
        scores = {c["champ"]: (c["justes"], c["total"]) for c in resultat["champs"]}
        self.assertEqual(scores["fournisseur"], (2, 2))
        self.assertEqual(scores["facture.ttc"], (0, 1))
        self.assertEqual(scores["offre.lignes.prix"], (2, 2))
        self.assertEqual(scores["type"], (2, 2))
        self.assertEqual(resultat["total"], sum(t for _, t in scores.values()))


def bilan_justesse_essai(fiches):
    return evaluation.bilan_justesse(REFERENCES, fiches)


class StabiliteTest(unittest.TestCase):
    def test_dix_lectures_identiques(self):
        resultat = bilan_stabilite("05.pdf", [fiche_05() for _ in range(10)])
        self.assertEqual(resultat["identiques"], 10)
        self.assertEqual(resultat["variables"], [])
        self.assertEqual(resultat["lectures"], 10)

    def test_champs_qui_varient_et_confiance_hors_comparaison(self):
        fiches = [fiche_05() for _ in range(7)] + [fiche_05(fournisseur="Berthoud & Fils") for _ in range(3)]
        for i, fiche in enumerate(fiches):
            fiche["confiance"] = 0.90 + i / 100
        fiches[0]["donnees"]["facture"]["ttc"] = "2954.350"
        resultat = bilan_stabilite("05.pdf", fiches)
        champs = {c["champ"]: c for c in resultat["champs"]}
        self.assertEqual(resultat["identiques"], 7)
        self.assertEqual(resultat["variables"], ["facture.fournisseur"])
        self.assertEqual(champs["facture.fournisseur"]["identiques"], 7)
        self.assertEqual([v["nombre"] for v in champs["facture.fournisseur"]["variantes"]], [7, 3])
        self.assertEqual(champs["facture.ttc"]["identiques"], 10)
        self.assertEqual(resultat["confiance"], {"min": 0.9, "max": 0.99})
        self.assertNotIn("confiance", champs)

    def test_lecture_en_erreur_compte_comme_variante(self):
        fiches = [fiche_05() for _ in range(9)] + [{"erreur": "Extraction refusée"}]
        resultat = bilan_stabilite("05.pdf", fiches)
        self.assertEqual(resultat["identiques"], 9)
        self.assertIn("erreur", resultat["variables"])
        self.assertIn("type", resultat["variables"])


class ReferencesTest(unittest.TestCase):
    def ecrire(self, contenu):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        chemin = Path(dossier.name) / "references.json"
        chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
        return chemin

    def test_plan_pret_et_appels(self):
        resultat = plan(self.ecrire(REFERENCES))
        self.assertTrue(resultat["pret"], resultat)
        self.assertEqual(resultat["appels"], 2 + 2 + 10 * 2)
        self.assertEqual(resultat["stabilite"], {"fichier": "05.pdf", "lectures": 10})
        self.assertEqual([d["fichier"] for d in resultat["documents"]], ["05.pdf", "06.pdf"])

    def test_a_remplir_bloque_le_plan_et_le_bilan(self):
        incomplet = copy.deepcopy(REFERENCES)
        incomplet["documents"]["05.pdf"]["facture"]["ttc"] = A_REMPLIR
        incomplet["documents"]["06.pdf"]["offre"]["validite"] = [A_REMPLIR]
        chemin = self.ecrire(incomplet)
        resultat = plan(chemin)
        self.assertFalse(resultat["pret"])
        self.assertEqual(resultat["manquants"], ["05.pdf.facture.ttc", "06.pdf.offre.validite[1]"])
        with self.assertRaises(ReferenceInvalide):
            bilan({"justesse": {}, "stabilite": []}, chemin)

    def test_references_mal_formees_refusees(self):
        cas = []
        for modifier in (
            lambda r: r["documents"]["05.pdf"]["facture"].update(ttc="2'954.35"),
            lambda r: r["documents"]["05.pdf"]["facture"].update(date="07.12.2026"),
            lambda r: r["documents"]["05.pdf"].update(empreinte="courte"),
            lambda r: r["documents"]["05.pdf"]["facture"].pop("numero"),
            lambda r: r.update(stabilite="inconnu.pdf"),
            lambda r: r["documents"]["06.pdf"]["offre"].update(lignes="aucune"),
        ):
            reference = copy.deepcopy(REFERENCES)
            modifier(reference)
            cas.append(reference)
        for reference in cas:
            with self.assertRaises(ReferenceInvalide):
                charger_references(self.ecrire(reference))
        self.assertFalse(plan(self.ecrire({"documents": []}))["pret"])

    def test_bilan_verifie_le_lot(self):
        chemin = self.ecrire(REFERENCES)
        complet = {"justesse": {"05.pdf": fiche_05(), "06.pdf": fiche_06()},
                   "stabilite": [fiche_05() for _ in range(10)]}
        resultat = bilan(complet, chemin)
        self.assertEqual(resultat["modele"], "gpt-6-luna")
        self.assertEqual(resultat["justesse"]["justes"], resultat["justesse"]["total"])
        self.assertEqual(resultat["stabilite"]["identiques"], 10)
        for mauvais in ({"justesse": {"05.pdf": fiche_05()}, "stabilite": complet["stabilite"]},
                        {"justesse": complet["justesse"], "stabilite": complet["stabilite"][:9]},
                        {"justesse": complet["justesse"], "stabilite": [1] * 10},
                        {"justesse": complet["justesse"]}, []):
            with self.assertRaises(ReferenceInvalide):
                bilan(mauvais, chemin)

    def test_fichier_du_depot_bien_forme(self):
        references = charger_references()
        self.assertIn(references["stabilite"], references["documents"])
        self.assertIsInstance(a_remplir(references["documents"]), list)

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Indiquez le ZIP du cours dans LOT_PDF.")
    def test_empreintes_correspondent_au_zip_du_cours(self):
        references = charger_references()
        with ZipFile(os.environ["LOT_PDF"]) as archive:
            contenus = {Path(nom).name: archive.read(nom) for nom in archive.namelist()}
        for nom, reference in references["documents"].items():
            self.assertEqual(empreinte(contenus[nom]), reference["empreinte"], nom)


if __name__ == "__main__":
    unittest.main()

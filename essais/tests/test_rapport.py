import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from commun import FAUSSE_CLE, PosteurFautif, PosteurParfait, dossier_temporaire, lot
import banc
import rapport


class RapportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier, cls.attendu = lot()

    def passer(self, classe, limite=None):
        resultats = dossier_temporaire(self) / "resultats.jsonl"
        posteur = classe(self.dossier, self.attendu)
        with patch("modele.HTTPSConnection", side_effect=AssertionError("Aucun appel réseau dans les tests")):
            banc.lancer(self.dossier, resultats, FAUSSE_CLE, limite, poster=posteur, afficher=lambda *_: None)
        return rapport.noter(self.attendu, rapport.charger_resultats(resultats)), posteur, resultats

    def appels_attendus(self, documents):
        textes = [d for d in documents if d["genre"] != "scan"]
        return sum(2 if d["types"][0] in ("facture", "offre") else 1 for d in textes)

    def test_modele_parfait_obtient_100(self):
        bilan, posteur, _ = self.passer(PosteurParfait)
        self.assertEqual(bilan["traites"], 200)
        self.assertFalse(bilan["erreurs"])
        for mesure in ("tri", "champs", "qr", "statut"):
            with self.subTest(mesure=mesure):
                self.assertGreater(bilan[mesure]["total"], 0)
                self.assertEqual(bilan[mesure]["justes"], bilan[mesure]["total"])
        self.assertEqual(bilan["statut"]["total"], 200)
        self.assertEqual(rapport.ecarts(bilan), [])
        self.assertEqual(len(posteur.appels), self.appels_attendus(self.attendu["documents"]))
        self.assertEqual(bilan["consommation"]["appels"], len(posteur.appels))
        texte = rapport.rapport_markdown(bilan, (1.0, 4.0))
        self.assertIn("Aucun écart.", texte)
        self.assertIn("| Tri (type accepté) | 200 | 200 | 100.0 % |", texte)

    def test_modele_fautif_reste_sous_100(self):
        bilan, _, _ = self.passer(PosteurFautif)
        self.assertLess(bilan["tri"]["justes"], bilan["tri"]["total"])
        self.assertLess(bilan["champs"]["justes"], bilan["champs"]["total"])
        self.assertLess(bilan["statut"]["justes"], bilan["statut"]["total"])
        champs = {ecart[1] for ecart in rapport.ecarts(bilan)}
        self.assertIn("type", champs)
        self.assertIn("facture.ttc", champs)
        offres = sum(d["types"][0] == "offre" for d in self.attendu["documents"])
        self.assertEqual(bilan["confusion"][("offre", "facture")], offres)

    def test_pilote_extrapole_au_lot_complet(self):
        bilan, posteur, _ = self.passer(PosteurParfait, limite=20)
        self.assertEqual(bilan["traites"], 20)
        consommation = bilan["consommation"]
        self.assertEqual(consommation["appels"], self.appels_attendus(self.attendu["documents"][:20]))
        self.assertEqual(round(consommation["estimation"][3]), self.appels_attendus(self.attendu["documents"]))
        self.assertGreater(consommation["estimation"][0], consommation["jetons"][0])

    def test_jetons_quelle_que_soit_la_forme(self):
        self.assertEqual(rapport.jetons({"input_tokens": 10, "output_tokens": 2}), (10, 2, 12))
        usage = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 11}
        self.assertEqual(rapport.jetons(usage), (7, 3, 11))
        self.assertEqual(rapport.jetons(None), (0, 0, 0))
        self.assertEqual(rapport.jetons({"input_tokens": "beaucoup"}), (0, 0, 0))

    def test_ligne_ecrit_le_rapport(self):
        _, _, resultats = self.passer(PosteurFautif, limite=20)
        sortie = resultats.parent / "rapport.md"
        with redirect_stdout(io.StringIO()) as console:
            rapport.principal(["--lot", str(self.dossier), "--resultats", str(resultats), "--sortie", str(sortie),
                               "--prix-entree", "1.5", "--prix-sortie", "6"])
        texte = sortie.read_text(encoding="utf-8")
        for titre in ("## Matrice de confusion du tri", "## Justesse par champ", "## Par langue", "## Par gabarit",
                      "## Par étiquette", "## Latence", "## Jetons et extrapolation", "## Écarts"):
            self.assertIn(titre, texte)
        self.assertIn("Coût avec 1.5", texte)
        self.assertIn("Documents traités : 20/200", console.getvalue())
        self.assertNotIn(FAUSSE_CLE, texte + console.getvalue())


if __name__ == "__main__":
    unittest.main()

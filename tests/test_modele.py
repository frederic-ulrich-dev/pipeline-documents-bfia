import base64
import json
import unittest
from unittest.mock import Mock, patch

from lecture import Document
from modele import ErreurModele, Modele, envoyer


class ModeleTest(unittest.TestCase):
    def setUp(self):
        self.poster = Mock()
        self.modele = Modele("", self.poster)
        self.doc = Document("offre.pdf", b"%PDF-original", "Rechnung")

    def test_tri_choix_et_texte_seulement(self):
        reponse = {"type": "choice", "choice": "facture", "confidence": 0.94}
        self.poster.return_value = {"answers": [reponse]}
        self.assertEqual(self.modele.trier(self.doc.texte), ("facture", 0.94))
        operation, corps, _ = self.poster.call_args.args
        self.assertEqual(operation, "decisions")
        self.assertEqual(corps["input"], "Rechnung")
        self.assertEqual(corps["model"], "gpt-6-luna")
        self.assertEqual(corps["questions"][0]["type"], "choice")
        self.assertNotIn("input_file", json.dumps(corps))
        reponse["confidence"] = 0.45
        self.assertEqual(self.modele.trier("Texte"), ("incertain", 0.45))

    def test_tri_indecidable_ou_malforme(self):
        self.poster.return_value = {"answers": [{"type": "choice", "choice": "incertain", "confidence": 0.93}]}
        self.assertEqual(self.modele.trier("Ambigu")[0], "incertain")
        for invalide in [{}, {"answers": []}, {"answers": [{"choice": "autre"}]}]:
            self.poster.return_value = invalide
            with self.assertRaises(ErreurModele):
                self.modele.trier("Texte")

    def test_pdf_original_et_schema_strict(self):
        for nature in ("facture", "offre"):
            commun = {"fournisseur": "Maison", "date": "2026-12-01"}
            piece = dict(commun, numero="F", ht="10.00", tva="0.80", ttc="10.80") if nature == "facture" else dict(
                commun, validite="30 jours", lignes=[{"designation": "Pose", "quantite": "1", "prix": "10.00"}])
            self.poster.return_value = sortie(json.dumps(piece))
            self.assertEqual(self.modele.extraire(self.doc, nature), piece)
            operation, corps, _ = self.poster.call_args.args
            self.assertEqual(operation, "responses")
            self.assertFalse(corps["store"])
            self.assertEqual(corps["model"], "gpt-6-luna")
            fichier = next(x for x in corps["input"][0]["content"] if x["type"] == "input_file")
            self.assertEqual(base64.b64decode(fichier["file_data"].split(",")[1]), self.doc.pdf)
            self.assertNotIn(self.doc.nom, json.dumps(fichier))
            forme = corps["text"]["format"]
            self.assertEqual(forme["type"], "json_schema")
            self.assertTrue(forme["strict"])
            self.assertFalse(forme["schema"]["additionalProperties"])
            self.assertCountEqual(forme["schema"]["required"], piece)

    def test_erreurs_ne_deviennent_pas_des_resultats(self):
        for resultat in [sortie("oops"), sortie("{}"), sortie("[]"), sortie('{"ht": "0"}'),
                         {"status": "incomplete"}, {"output": [{"content": [{"type": "refusal"}]}]}]:
            self.poster.return_value = resultat
            with self.assertRaises(ErreurModele):
                self.modele.extraire(self.doc, "facture")

    @patch("modele.HTTPSConnection")
    def test_http_ne_divulgue_pas_la_reponse(self, connexion):
        service = connexion.return_value
        reponse = service.getresponse.return_value
        for statut in (400, 401, 403, 404, 429, 502):
            reponse.status = statut
            reponse.read.return_value = b"fragment confidentiel"
            with self.assertRaises(ErreurModele) as contexte:
                envoyer("decisions", {}, "")
            self.assertNotIn("fragment", str(contexte.exception))
            self.assertIn(str(statut), str(contexte.exception))
        service.request.side_effect = TimeoutError()
        with self.assertRaises(ErreurModele):
            envoyer("responses", {}, "")
        service.close.assert_called()


def sortie(texte):
    return {"status": "completed", "output": [
        {"type": "reasoning"}, {"type": "message", "content": [{"type": "output_text", "text": texte}]}
    ]}

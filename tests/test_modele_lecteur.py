import json
import unittest
from unittest.mock import Mock, patch

from lecture import Document, MAX_PAGES
from modele import ErreurModele, Modele
from pipeline import traiter


def reponse(piece):
    sortie = {"type": "output_text", "text": json.dumps(piece)}
    return {"status": "completed", "output": [{"type": "message", "content": [sortie]}]}


def exemple(nature):
    piece = {
        "fournisseur": "Atelier", "date": "2026-12-01", "echeance": None,
        "destinataire": {"nom": "Hôtel", "rue": "des Alpes", "numero": "5a", "npa": None, "localite": "Valais"},
        "annotations": [{"page": 1, "extrait": "Atelier, le 1er décembre 2026",
                         "titre": "Date d’émission", "explication": "L’atelier a émis ce document le 1er décembre."}],
    }
    if nature == "autre":
        return dict(piece, objet="Invitation à la visite de l’atelier", action="Confirmer sa présence")
    piece.update(numero="A1", ht="10.00", tva="0.80", ttc="10.80",
                 lignes=[{"designation": "Pose", "quantite": "1", "prix": "10.00"}])
    if nature == "offre":
        piece["validite"] = "30 jours"
    return piece


class ModeleLecteurTest(unittest.TestCase):
    def setUp(self):
        self.doc = Document("local.pdf", b"%PDF-test", "Atelier, le 1er décembre 2026")
        self.poster = Mock()
        self.modele = Modele("", self.poster)

    def verifier_schema(self, schema):
        if schema["type"] == "object":
            self.assertFalse(schema["additionalProperties"])
            self.assertCountEqual(schema["required"], schema["properties"])
            for champ in schema["properties"].values():
                self.verifier_schema(champ)
        if schema["type"] == "array":
            self.verifier_schema(schema["items"])

    @patch("pipeline.lire_qr", return_value=None)
    def test_une_extraction_stricte_par_piece_apres_le_tri(self, qr):
        for nature in ("facture", "offre", "autre"):
            with self.subTest(nature=nature):
                self.poster.reset_mock()
                choix = {"type": "choice", "choice": nature, "confidence": 0.95}
                piece = exemple(nature)
                self.poster.side_effect = [{"answers": [choix]}, reponse(piece)]
                fiche = traiter(self.doc, self.modele, lecteur=True)
                self.assertEqual(fiche["donnees"][nature], piece)
                self.assertEqual(fiche["statut"], "à vérifier" if nature == "facture" else "ok")
                self.assertEqual([appel.args[0] for appel in self.poster.call_args_list], ["decisions", "responses"])
                corps = self.poster.call_args.args[1]
                self.assertFalse(corps["store"])
                self.assertNotIn(self.doc.nom, json.dumps(corps))
                self.assertEqual(corps["input"][0]["content"][0]["type"], "input_file")
                format_sortie = corps["text"]["format"]
                self.assertTrue(format_sortie["strict"])
                schema = format_sortie["schema"]
                self.verifier_schema(schema)
                annotation = schema["properties"]["annotations"]["items"]["properties"]
                self.assertEqual(annotation["page"]["type"], "integer")
                self.assertEqual(annotation["page"]["minimum"], 1)
                self.assertEqual(annotation["extrait"]["type"], "string")
        qr.assert_called_once_with(self.doc.pdf)

    def test_autre_confirme_exige_un_objet_explicite_sans_refaire_le_tri(self):
        for objet in (None, "   ", "…", "N/A", "Autre", "Courrier", "Objet non précisé", "Invitation"):
            with self.subTest(objet=objet):
                self.poster.reset_mock()
                self.poster.return_value = reponse(dict(exemple("autre"), objet=objet))
                fiche = traiter(self.doc, self.modele, "autre", lecteur=True)
                self.assertEqual(fiche["statut"], "à vérifier")
                self.assertIn("objet", fiche["motif"].lower())
                self.assertEqual([appel.args[0] for appel in self.poster.call_args_list], ["responses"])

    def test_incertain_sans_envoi_du_pdf(self):
        self.poster.return_value = {"answers": [{"type": "choice", "choice": "offre", "confidence": 0.2}]}
        fiche = traiter(self.doc, self.modele, lecteur=True)
        self.assertEqual(fiche["statut"], "à vérifier")
        self.assertEqual(fiche["donnees"], {})
        self.assertEqual([appel.args[0] for appel in self.poster.call_args_list], ["decisions"])

    def test_annotation_invalide_refusee_sans_divulgation(self):
        for modification in ({"page": True}, {"page": 0}, {"page": MAX_PAGES + 1}, {"page": "1"},
                             {"titre": None}, {"explication": "   "}, {"extrait": ""}, {"inconnu": "texte"}):
            with self.subTest(modification=modification):
                piece = exemple("autre")
                piece["annotations"][0].update(modification)
                self.poster.return_value = reponse(piece)
                with self.assertRaises(ErreurModele) as erreur:
                    self.modele.extraire(self.doc, "autre", lecteur=True)
                self.assertNotIn("Atelier", str(erreur.exception))

    def test_adresse_structuree_meme_si_absente(self):
        piece = exemple("offre")
        piece["destinataire"] = dict.fromkeys(piece["destinataire"])
        piece["annotations"] = []
        self.poster.return_value = reponse(piece)
        self.assertEqual(self.modele.extraire(self.doc, "offre", lecteur=True), piece)
        for invalide in (None, {"nom": "Hôtel"}, dict(piece["destinataire"], numero=5)):
            self.poster.return_value = reponse(dict(piece, destinataire=invalide))
            with self.assertRaises(ErreurModele):
                self.modele.extraire(self.doc, "offre", lecteur=True)

import unittest
from unittest.mock import Mock, patch

from lecture import Document
from pipeline import traiter


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.doc = Document("offre.pdf", b"%PDF-1", "Rechnung")
        self.modele = Mock()
        self.modele.trier.return_value = ("facture", 0.95)
        self.modele.extraire.return_value = {
            "fournisseur": "Entreprise", "date": "2026-10-20", "numero": "F-1",
            "ht": "2733.00", "tva": "221.37", "ttc": "2954.35"
        }

    @patch("pipeline.lire_qr")
    def test_ordre_et_controle_independant(self, qr):
        qr.return_value = {"montant": "2932.65", "devise": "CHF", "reference": "R", "iban": "Compte"}
        trace = Mock()
        trace.attach_mock(self.modele, "modele")
        trace.attach_mock(qr, "qr")
        fiche = traiter(self.doc, self.modele)
        self.assertEqual([appel[0] for appel in trace.mock_calls], ["modele.trier", "qr", "modele.extraire"])
        self.assertEqual(fiche["statut"], "à vérifier")
        self.assertIn("21.70", fiche["motif"])
        self.assertEqual(fiche["type"], "facture")
        self.assertEqual(fiche["donnees"]["qr"], qr.return_value)
        self.assertEqual(fiche["fichier"], "offre.pdf")

    def test_incertain_et_autre_sans_extraction(self):
        for nature in ("incertain", "autre"):
            self.modele.trier.return_value = nature, 0.56
            fiche = traiter(self.doc, self.modele)
            self.assertEqual(fiche["type"], nature)
            self.assertEqual(fiche["donnees"], {})
        self.modele.extraire.assert_not_called()

    def test_scan_sans_texte(self):
        fiche = traiter(Document("scan.pdf", b"p", ""), self.modele)
        self.assertEqual(fiche["type"], "incertain")
        self.assertEqual(fiche["statut"], "à vérifier")
        self.assertFalse(self.modele.mock_calls)

    @patch("pipeline.lire_qr")
    def test_correction_manuelle_offre_sans_nouveau_tri(self, qr):
        self.modele.extraire.return_value = {
            "fournisseur": "Exemple", "date": "2026-10-20", "validite": "30 jours",
            "lignes": [{"designation": "Transport", "quantite": "1", "prix": "20.00"}]
        }
        fiche = traiter(self.doc, self.modele, "offre")
        self.modele.trier.assert_not_called()
        qr.assert_not_called()
        self.assertEqual(fiche["statut"], "ok")
        self.assertTrue(fiche["manuel"])
        self.assertIn("offre", fiche["donnees"])
        with self.assertRaises(ValueError):
            traiter(self.doc, self.modele, "impossible")

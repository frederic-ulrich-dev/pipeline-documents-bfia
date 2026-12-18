import io
import os
import unittest
from zipfile import ZipFile

import pypdfium2 as pdf

from lecture import Document, PdfInvalide, lire_qr, lire_texte, paiement


def pdf_vide(pages=1):
    sortie = io.BytesIO()
    with pdf.PdfDocument.new() as objet:
        for _ in range(pages):
            objet.new_page(100, 100).close()
        objet.save(sortie)
    return sortie.getvalue()


class LectureTest(unittest.TestCase):
    def test_qr_suisse_garde_positions_vides(self):
        lignes = ["SPC", "0200", "1", "Compte"] + [""] * 14 + ["", "CHF"]
        lignes.extend([""] * 7 + ["SCOR", "Reference", "", "EPD"])
        qr = paiement("\r\n".join(lignes))
        self.assertEqual(qr, {"iban": "Compte", "montant": None, "devise": "CHF", "reference": "Reference"})
        self.assertIsNone(paiement("https://example.org"))
        self.assertIsNone(paiement("SPC\n0200\n1"))

    def test_document_sans_texte(self):
        fichier = pdf_vide()
        self.assertEqual(lire_texte(fichier), "")
        self.assertIsNone(lire_qr(fichier))
        self.assertEqual(Document.ouvrir("scan.pdf", fichier).texte, "")

    def test_refuse_pdf_invalide_ou_trop_long(self):
        for contenu in (b"", b"oooo", b"%PDF-incomplet", pdf_vide(11)):
            with self.assertRaises(PdfInvalide):
                Document.ouvrir("x.pdf", contenu)

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour les huit documents du cours")
    def test_lot_reel(self):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            fichiers = sorted(n for n in lot.namelist() if n.lower().endswith(".pdf"))
            self.assertEqual(len(fichiers), 8)
            attendus = ["1568.95", "3072.20", "1469.10", None, "2932.65"]
            for i, nom in enumerate(fichiers):
                with self.subTest(document=i + 1):
                    doc = Document.ouvrir("renomme.pdf", lot.read(nom))
                    self.assertTrue(doc.texte)
                    qr = lire_qr(doc.pdf)
                    if i < 5:
                        self.assertEqual(qr["montant"], attendus[i])
                        self.assertTrue(qr["iban"] and qr["reference"])
                        self.assertEqual(qr["devise"], "CHF")
                    else:
                        self.assertIsNone(qr)

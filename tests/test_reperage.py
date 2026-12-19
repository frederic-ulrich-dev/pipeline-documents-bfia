import ctypes
import io
import os
import struct
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import pypdfium2 as pdf

from lecture import PdfInvalide
from reperage import inventorier, rendre_page


def fabriquer(lignes=(), rotation=0, pages=1):
    sortie = io.BytesIO()
    with pdf.PdfDocument.new() as document:
        for _ in range(pages):
            page = document.new_page(360, 240)
            for x, y, libelle in lignes:
                objet = pdf.raw.FPDFPageObj_NewTextObj(document, b"Helvetica", 12)
                chaine = (ctypes.c_ushort * (len(libelle) + 1))(*map(ord, libelle))
                pdf.raw.FPDFText_SetText(objet, chaine)
                pdf.raw.FPDFPageObj_SetFillColor(objet, 255, 0, 0, 255)
                pdf.raw.FPDFPageObj_Transform(objet, 1, 0, 0, 1, x, y)
                pdf.raw.FPDFPage_InsertObject(page, objet)
            page.set_rotation(rotation)
            page.gen_content()
            page.close()
        document.save(sortie)
    return sortie.getvalue()


def lire_png(test, png):
    test.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
    position = 8
    donnees = bytearray()
    while position < len(png):
        taille, nom = struct.unpack_from(">I4s", png, position)
        payload = png[position + 8:position + 8 + taille]
        crc, = struct.unpack_from(">I", png, position + 8 + taille)
        test.assertEqual(crc, zlib.crc32(nom + payload))
        if nom == b"IHDR":
            largeur, hauteur, bits, couleur = struct.unpack_from(">IIBB", payload)
            test.assertEqual((bits, couleur), (8, 2))
        if nom == b"IDAT":
            donnees.extend(payload)
        position += taille + 12
    test.assertEqual(nom, b"IEND")
    image = zlib.decompress(donnees)
    test.assertEqual(len(image), hauteur * (largeur * 3 + 1))
    return largeur, hauteur, image


class ReperageTest(unittest.TestCase):
    def test_lignes_triees_et_identifiants_uniques_par_document(self):
        contenu = fabriquer([
            (24, 140, "TVA 8.1 %"), (279, 140, "10.20"),
            (24, 195, "Transport"), (180, 195, "2"),
            (225, 195, "10.00"), (285, 195, "20.00")
        ], pages=2)
        pages = inventorier(contenu)
        self.assertEqual([p["numero"] for p in pages], [1, 2])
        for page in pages:
            self.assertEqual(page["avertissement"], "")
            self.assertEqual([z["texte"] for z in page["zones"]],
                             ["Transport 2 10.00 20.00", "TVA 8.1 % 10.20"])
            for zone in page["zones"]:
                self.assertEqual(set(zone), {"id", "type", "texte", "rect"})
                self.assertEqual(zone["type"], "texte")
                x, y, largeur, hauteur = zone["rect"]
                self.assertTrue(0 <= x < x + largeur <= 1)
                self.assertTrue(0 <= y < y + hauteur <= 1)
        self.assertEqual(len({z["id"] for p in pages for z in p["zones"]}), 4)

    def test_couleurs_et_alignement_pour_les_quatre_rotations(self):
        for rotation in (0, 90, 180, 270):
            with self.subTest(rotation=rotation):
                contenu = fabriquer([(50, 180, "Transport")], rotation)
                page, = inventorier(contenu)
                zone, = page["zones"]
                w, h, image = lire_png(self, rendre_page(contenu, 1))
                self.assertEqual((w, h), (page["largeur"], page["hauteur"]))
                self.assertAlmostEqual(w / h, 2 / 3 if rotation % 180 else 3 / 2)
                x, y, largeur, hauteur = zone["rect"]
                rouge = b"\xff\x00\x00"
                zone_rouge = any(rouge in image[i * (3*w+1) + 1 + 3*int(w*x):
                                                i * (3*w+1) + 1 + 3*int(w*(x+largeur))]
                                 for i in range(int(h*y), int(h*(y+hauteur))))
                self.assertTrue(zone_rouge)

    def test_scan_garde_la_page_et_signale_le_texte_absent(self):
        contenu = fabriquer()
        page, = inventorier(contenu)
        self.assertEqual(page["zones"], [])
        self.assertIn("texte", page["avertissement"])
        lire_png(self, rendre_page(contenu, 1))

    def test_code_quelconque_masque_sa_charge_et_separe_les_colonnes(self):
        contenu = fabriquer([(15, 178, "Recu"), (119, 178, "Section"), (285, 178, "Adresse"),
                             (15, 120, "Gauche"), (285, 120, "Droite")])
        coins = SimpleNamespace(top_left=SimpleNamespace(x=300, y=200),
                                top_right=SimpleNamespace(x=500, y=200),
                                bottom_left=SimpleNamespace(x=300, y=400),
                                bottom_right=SimpleNamespace(x=500, y=400))
        code = SimpleNamespace(position=coins, text="https://example.org")
        with patch("lecture.zxingcpp.read_barcodes", return_value=[code]):
            page, = inventorier(contenu)
        qr, = [z for z in page["zones"] if z["type"] == "qr"]
        self.assertEqual(qr["texte"], "Code QR")
        self.assertNotIn("paiement", qr)
        self.assertNotIn(code.text, str(page))
        self.assertEqual({z["texte"] for z in page["zones"] if z["type"] == "texte"},
                         {"Recu", "Section", "Adresse", "Gauche", "Droite"})

    def test_refuse_donnees_invalides_et_pages_inexistantes(self):
        for invalide in (b"", b"%PDF-casse", fabriquer(pages=11)):
            with self.assertRaises(PdfInvalide):
                inventorier(invalide)
            with self.assertRaises(PdfInvalide):
                rendre_page(invalide, 1)
        for numero in (0, -1, 2, 1.0, True, "1", None):
            with self.assertRaises(PdfInvalide):
                rendre_page(fabriquer(), numero)

    def test_troncature_explicite(self):
        contenu = fabriquer([(30, 180, "A"), (30, 140, "B"), (30, 100, "C")])
        with patch("reperage.MAX_FRAGMENTS", 2):
            page, = inventorier(contenu)
        self.assertEqual(len(page["zones"]), 2)
        self.assertTrue(page["avertissement"])

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour les huit documents du cours")
    def test_lot_du_cours(self):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            noms = sorted(n for n in lot.namelist() if n.lower().endswith(".pdf"))
            self.assertEqual(len(noms), 8)
            for numero, nom in enumerate(noms, 1):
                with self.subTest(document=numero):
                    contenu = lot.read(nom)
                    page, = inventorier(contenu)
                    w, h, _ = lire_png(self, rendre_page(contenu, 1))
                    self.assertEqual((w, h), (page["largeur"], page["hauteur"]))
                    self.assertEqual(page["avertissement"], "")
                    zones = page["zones"]
                    textes = [z for z in zones if z["type"] == "texte"]
                    codes = [z for z in zones if z["type"] == "qr"]
                    self.assertTrue(textes)
                    self.assertEqual(len(codes), int(numero <= 5))
                    if codes:
                        qr, = codes
                        self.assertEqual(qr["texte"], "QR-facture")
                        self.assertTrue(qr["paiement"]["iban"])
                        self.assertEqual(qr["paiement"]["montant"] is None, numero == 4)
                        x, y, largeur, hauteur = qr["rect"]
                        for zone in textes:
                            a, b, u, v = zone["rect"]
                            self.assertTrue(a + u <= x or x + largeur <= a or b + v <= y or y + hauteur <= b)
                    if numero == 5:
                        self.assertTrue(any("TVA 8.1 % 221.37" in z["texte"] for z in textes))
                        self.assertTrue(any("TOTAL À PAYER 2'954.35" in z["texte"].upper() for z in textes))
                    if numero == 6:
                        produits = [z for z in textes if z["rect"][2] > .8 and
                                    z["texte"].split()[-1][-1].isdigit()]
                        self.assertEqual(len(produits), 4)

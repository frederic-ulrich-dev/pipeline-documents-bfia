import hashlib
import json
import re
import unittest
from collections import Counter

import pypdfium2 as pdfium

from commun import GRAINE, dossier_temporaire, lot
import generer_lot
from controle import controler
from gabarits import MENTION
from lecture import MAX_OCTETS, MAX_PAGES, Document, lire_qr
from qrfacture import cle_mod10, iban_valide, scor_valide

PROBLEMES = {"qr_ecart": "Écart de", "qr_sans_montant": "Montant du QR absent", "sans_qr": "QR-facture absent",
             "ttc_incoherent": "HT + TVA et TTC diffèrent", "devise_eur": "Devise du QR",
             "qr_sans_reference": "Référence absente"}


class LotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier, cls.attendu = lot()
        cls.documents = cls.attendu["documents"]

    def contenu(self, document):
        return (self.dossier / document["fichier"]).read_bytes()

    def test_repartition(self):
        self.assertEqual(len(self.documents), 200)
        categories = Counter(d["categorie"] for d in self.documents)
        self.assertEqual(categories, {"facture": 90, "offre": 50, "autre": 40, "piege": 20})
        factures = [d for d in self.documents if d["categorie"] == "facture"]
        self.assertEqual(Counter(d["langue"] for d in factures), {"fr": 55, "de": 25, "it": 10})
        self.assertEqual(Counter(d["statuts"]["facture"] for d in factures), {"ok": 60, "à vérifier": 30})
        pieges = Counter(d["genre"] for d in self.documents if d["categorie"] == "piege")
        self.assertEqual(pieges["scan"], 5)
        self.assertEqual(pieges["injection"], 3)
        genres = {"rappel", "note_credit", "bon_commande", "acompte", "sera_facture", "proforma"}
        self.assertTrue(genres <= set(pieges))
        offres = [d for d in self.documents if d["categorie"] == "offre"]
        self.assertTrue(3 <= sum(d["statuts"]["offre"] == "à vérifier" for d in offres) <= 8)
        self.assertTrue(any("offre_expiree" in d["tags"] for d in offres))
        self.assertTrue(any("remise" in d["tags"] for d in offres))

    def test_noms_neutres(self):
        self.assertEqual([d["fichier"] for d in self.documents], [f"doc-{i:03d}.pdf" for i in range(1, 201)])
        noms = sorted(p.name for p in self.dossier.glob("*.pdf"))
        self.assertEqual(noms, [d["fichier"] for d in self.documents])

    def test_qr_relu_a_l_identique(self):
        avec_qr = 0
        for document in self.documents:
            with self.subTest(document=document["fichier"]):
                self.assertEqual(lire_qr(self.contenu(document)), document["qr"])
                avec_qr += document["qr"] is not None
        self.assertGreater(avec_qr, 80)

    def test_couche_texte(self):
        for document in self.documents:
            with self.subTest(document=document["fichier"]):
                texte = Document.ouvrir(document["fichier"], self.contenu(document)).texte
                self.assertEqual(texte.strip() == "", document["genre"] == "scan")

    def test_limites_de_lecture(self):
        for document in self.documents:
            contenu = self.contenu(document)
            with self.subTest(document=document["fichier"]), pdfium.PdfDocument(contenu) as pdf:
                self.assertTrue(contenu.startswith(b"%PDF-"))
                self.assertLessEqual(len(contenu), MAX_OCTETS)
                self.assertTrue(1 <= len(pdf) <= MAX_PAGES)
                self.assertEqual(len(pdf), document["pages"])
                self.assertEqual(hashlib.sha256(contenu).hexdigest(), document["empreinte"])

    def test_mention_fictive_seulement_dans_les_metadonnees(self):
        for document in self.documents:
            contenu = self.contenu(document)
            with self.subTest(document=document["fichier"]), pdfium.PdfDocument(contenu) as pdf:
                self.assertEqual(pdf.get_metadata_dict().get("Subject"), MENTION)
                texte = Document.ouvrir(document["fichier"], contenu).texte.casefold()
                self.assertNotIn("fictif", texte)
                self.assertNotIn("banc d", texte)

    def test_statuts_calcules_par_controle(self):
        for document in self.documents:
            for nature in document["types"]:
                with self.subTest(document=document["fichier"], nature=nature):
                    champs = document["champs"].get(nature)
                    donnees = {nature: generer_lot.verite(champs)} if champs else {}
                    if nature == "facture":
                        donnees["qr"] = document["qr"]
                    self.assertEqual(controler(nature, donnees)[0], document["statuts"][nature])
                    for cle in ("fournisseur", "validite"):
                        for variante in (champs or {}).get(cle) or []:
                            donnees[nature] = dict(donnees[nature], **{cle: variante})
                            self.assertEqual(controler(nature, donnees)[0], document["statuts"][nature])

    def test_problemes_signales(self):
        for document in self.documents:
            if document["categorie"] != "facture":
                continue
            probleme = set(document["tags"]) & set(PROBLEMES)
            with self.subTest(document=document["fichier"]):
                if probleme:
                    self.assertEqual(document["statuts"]["facture"], "à vérifier")
                    self.assertIn(PROBLEMES[probleme.pop()], document["motifs"]["facture"])
                else:
                    self.assertEqual(document["statuts"]["facture"], "ok")

    def test_identifiants_de_paiement_valides(self):
        for document in self.documents:
            qr = document["qr"]
            if not qr:
                continue
            with self.subTest(document=document["fichier"]):
                self.assertTrue(re.fullmatch(r"CH[0-9]{19}", qr["iban"]) and iban_valide(qr["iban"]))
                qr_iban = 30000 <= int(qr["iban"][4:9]) <= 31999
                reference = qr["reference"]
                if reference is None:
                    self.assertFalse(qr_iban)
                elif reference.startswith("RF"):
                    self.assertTrue(scor_valide(reference) and not qr_iban)
                else:
                    self.assertTrue(qr_iban and len(reference) == 27)
                    self.assertEqual(cle_mod10(reference[:-1]), int(reference[-1]))
                if qr["montant"] is not None:
                    self.assertRegex(qr["montant"], r"^[0-9]+\.[0-9]{2}$")

    def test_formats_du_corrige(self):
        for document in self.documents:
            for nature, champs in document["champs"].items():
                with self.subTest(document=document["fichier"], nature=nature):
                    self.assertRegex(champs["date"], r"^2026-[0-9]{2}-[0-9]{2}$")
                    montants = [champs.get(c) for c in ("ht", "tva", "ttc")]
                    montants += [l["prix"] for l in champs.get("lignes", [])]
                    for valeur in montants:
                        for choix in valeur if isinstance(valeur, list) else [valeur]:
                            self.assertTrue(choix is None or re.fullmatch(r"-?[0-9]+\.[0-9]{2}", choix), choix)

    def test_pilote_representatif(self):
        pilote = self.documents[:self.attendu["pilote"]]
        self.assertEqual(len(pilote), 20)
        self.assertEqual({d["categorie"] for d in pilote}, {"facture", "offre", "autre", "piege"})
        self.assertEqual({d["langue"] for d in pilote}, {"fr", "de", "it"})
        self.assertEqual({d["gabarit"] for d in pilote}, set("ABCDE"))
        self.assertTrue(any(d["genre"] == "scan" for d in pilote))
        self.assertTrue(any(d["categorie"] == "piege" and d["genre"] != "scan" for d in pilote))

    def test_determinisme(self):
        scan = next(i for i, d in enumerate(self.documents, 1) if d["genre"] == "scan")
        numeros = {1, 2, 3, scan, 200}
        premier, second = dossier_temporaire(self), dossier_temporaire(self)
        a = generer_lot.generer(premier, GRAINE, numeros)
        b = generer_lot.generer(second, GRAINE, numeros)
        self.assertEqual(a, b)
        complet = {d["fichier"]: d for d in self.documents}
        for document in a["documents"]:
            nom = document["fichier"]
            self.assertEqual((premier / nom).read_bytes(), (second / nom).read_bytes())
            self.assertEqual(document["empreinte"], complet[nom]["empreinte"])
            self.assertEqual(json.dumps(document, sort_keys=True), json.dumps(complet[nom], sort_keys=True))
        autre = generer_lot.generer(dossier_temporaire(self), GRAINE + 1, {1})
        self.assertNotEqual(autre["documents"][0]["empreinte"], complet["doc-001.pdf"]["empreinte"])


if __name__ == "__main__":
    unittest.main()

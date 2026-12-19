import os
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from analyse import preparer
from lecture import Document, PdfInvalide
from pipeline import traiter
from reperage import inventorier


def page(*textes, numero=1):
    return {"numero": numero, "avertissement": "", "zones": [
        {"texte": s, "type": "texte", "id": f"p{numero}-{i}", "rect": [0.1, i / 20, 0.3, 0.02]}
        for i, s in enumerate(textes)
    ]}


def paiement(montant):
    return {"type": "qr", "texte": "QR-facture", "rect": [.4, .72, .2, .2], "id": "code",
            "paiement": {"devise": "CHF", "montant": montant, "iban": "Compte", "reference": "Ref"}}


def autre(extrait):
    annotation = {"page": 1, "extrait": extrait, "titre": "Modalité", "explication": "Réservation conseillée."}
    return {"type": "autre", "donnees": {"autre": {"objet": "Visite", "annotations": [annotation]}},
            "statut": "ok", "motif": ""}


class AnalyseTest(unittest.TestCase):
    def test_reutiliser_le_qr_inventorie_et_refuser_les_bulletins_contradictoires(self):
        doc = Document("test.pdf", b"indisponible", "Facture")
        p = page("FACTURE")
        p["zones"].append(paiement("100.00"))
        modele = Mock()
        modele.extraire.return_value = {}
        with patch("pipeline.lire_qr") as decoder:
            f = traiter(doc, modele, "facture", lecteur=True, pages=[p])
            decoder.assert_not_called()
            self.assertEqual(f["donnees"]["qr"]["montant"], "100.00")
            p["zones"].append(paiement("101.00"))
            with self.assertRaises(PdfInvalide):
                traiter(doc, modele, "facture", lecteur=True, pages=[p])

    def test_une_cotisation_future_n_est_pas_un_appel_a_payer(self):
        l = preparer([page("Invitation", "Participation offerte. La cotisation de CHF 60 sera facturée en juin.")])
        self.assertIn("paiement immédiat", l["pages"][0]["zones"][1]["detail"])

    def test_comparer_le_qr_au_corps_et_non_a_la_copie_du_montant(self):
        p = page("FACTURE", "TOTAL À PAYER 120.00", "Section paiement", "100.00")
        p["zones"].append(paiement("100.00"))
        fiche = {"type": "facture", "donnees": {"facture": {"ttc": "120.00"}}, "motif": "", "statut": "ok"}
        lecture = preparer([p], fiche)
        self.assertEqual(fiche["statut"], "à vérifier")
        self.assertIn("20.00", fiche["motif"])
        self.assertIn("Destinataire", fiche["motif"])
        zone = lecture["pages"][0]["zones"][-1]
        self.assertEqual(zone["etat"], "anomalie")
        self.assertEqual(zone["liens"], ["p1-1"])
        self.assertNotIn("paiement", zone)
        self.assertEqual(p["zones"][1]["etat"], "anomalie")

    def test_aucun_montant_qr_suppose(self):
        p = page("RECHNUNG", "TOTAL ZU BEZAHLEN 37.00")
        p["zones"].append(paiement(None))
        l = preparer([p])
        qr = l["pages"][0]["zones"][-1]
        self.assertIn("absent", qr["detail"].casefold())
        self.assertNotIn("écart de", qr["detail"].casefold())

    def test_une_annotation_doit_se_rattacher_a_la_bonne_page(self):
        texte = "Découverte des caves de la région"
        l = preparer([page(texte), page(texte, numero=2)], autre(texte))
        self.assertEqual(l["pages"][0]["zones"][0]["source"], "Extraction du modèle")
        self.assertEqual(l["pages"][1]["zones"][0]["etat"], "inconnu")
        self.assertEqual(l["couverture"]["pourcentage"], 50)
        self.assertEqual(l["non_liees"], 0)

    def test_ne_pas_deviner_un_lien_ambigu_ou_inexistant(self):
        for texte in ("Un extrait en double", "Extrait absent", "en"):
            f = autre(texte)
            l = preparer([page("Un extrait en double", "Un extrait en double")], f)
            self.assertEqual(l["non_liees"], 1)
            self.assertEqual(l["couverture"]["analysees"], 0)
            self.assertEqual(f["statut"], "à vérifier")

    def test_une_alerte_du_modele_reste_si_les_controles_locaux_passent(self):
        f = autre("Répondre avant vendredi")
        f.update(statut="à vérifier", motif="Lecture partielle")
        preparer([page("Répondre avant vendredi")], f)
        self.assertIn("Lecture partielle", f["motif"])
        self.assertEqual(f["statut"], "à vérifier")

    def test_extrait_tronque_ou_repete_dans_une_ligne(self):
        for contenu in ("Montage le 12 mai", "Montage le 1 juin, Montage le 1 mai"):
            l = preparer([page(contenu)], autre("Montage le 1"))
            self.assertEqual(l["non_liees"], 1)
            self.assertEqual(l["couverture"]["analysees"], 0)

    def test_lecture_et_notes_sans_coordonnees_de_reglement(self):
        valeur = "0" * 27
        f = autre("Visite du musée")
        f["donnees"]["autre"]["annotations"][0]["explication"] = "Note " + valeur
        l = preparer([page("Visite du musée", "Référence " + valeur)], f)
        self.assertNotIn(valeur, str(l))

    def test_confronter_la_ligne_extraite_et_la_ligne_imprimee(self):
        piece = {"lignes": [{"designation": "Produit", "quantite": "1", "prix": "5.00"}]}
        fiche = {"type": "offre", "donnees": {"offre": piece}, "motif": "", "statut": "ok"}
        l = preparer([page("OFFRE", "Produit 2 100.00 200.00")], fiche)
        self.assertEqual(fiche["statut"], "à vérifier")
        self.assertIn("Produit", fiche["motif"])
        self.assertEqual(l["pages"][0]["zones"][1]["etat"], "anomalie")

    def test_chiffres_et_espaces_dans_une_ligne_valide(self):
        piece = {"lignes": [{"designation": "Service  1", "quantite": "2.00", "prix": "100"}]}
        fiche = {"type": "offre", "donnees": {"offre": piece}, "motif": "", "statut": "ok"}
        l = preparer([page("OFFRE", "Service 1 2 100.00 200.00")], fiche)
        self.assertEqual(fiche["statut"], "ok")
        self.assertEqual(l["pages"][0]["zones"][1]["etat"], "controle")

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour les pièces du cours")
    def test_lot_sans_cle_ni_nom_de_fichier(self):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            for i, nom in enumerate(sorted(n for n in lot.namelist() if n.lower().endswith(".pdf")), 1):
                with self.subTest(piece=i):
                    l = preparer(inventorier(lot.read(nom)))
                    zones = l["pages"][0]["zones"]
                    self.assertEqual(l["nature"], "facture" if i <= 5 else "offre" if i <= 7 else "autre")
                    self.assertGreater(l["couverture"]["analysees"], 2)
                    if i <= 5:
                        self.assertEqual(l["destinataire"]["etat"], "controle")
                        qr = next(z for z in zones if z["type"] == "qr")
                        self.assertEqual(qr["etat"], "controle" if i <= 3 else "anomalie")
                    if i == 5:
                        self.assertIn("21.70", qr["detail"])
                    if i == 6:
                        self.assertTrue({"garantie", "ligne", "validite"} <= {z.get("champ") for z in zones})
                    if i == 8:
                        self.assertTrue({"inscription", "cotisation"} <= {z.get("champ") for z in zones})

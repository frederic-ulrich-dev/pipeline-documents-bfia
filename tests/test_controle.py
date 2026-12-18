import unittest

from controle import controler


class ControleTest(unittest.TestCase):
    def setUp(self):
        self.facture = {
            "fournisseur": "Laiterie", "date": "2026-12-01", "numero": "F-1",
            "ht": "1451.40", "tva": "117.56", "ttc": "1568.95",
        }
        self.qr = {"iban": "Compte fictif", "reference": "RF exemple", "montant": "1568.95", "devise": "CHF"}
        self.donnees = {"facture": self.facture, "qr": self.qr}

    def verifier_facture(self):
        return controler("facture", self.donnees)

    def test_montant_concordant_malgre_arrondi_du_total_imprime(self):
        self.assertEqual(self.verifier_facture(), ("ok", ""))

    def test_montant_absent_ne_vaut_pas_zero(self):
        self.qr["montant"] = None
        self.assertIn("Montant du QR absent", self.verifier_facture()[1])
        self.qr["montant"] = "0.00"
        self.assertIn("Écart", self.verifier_facture()[1])
        self.facture.update(ht="0.00", tva="0.00", ttc="0.00")
        self.assertEqual(self.verifier_facture(), ("ok", ""))

    def test_ecart_du_05(self):
        self.qr["montant"] = "2932.65"
        self.facture.update(ht="2733.00", tva="221.37", ttc="2954.35")
        statut, motif = self.verifier_facture()
        self.assertEqual(statut, "à vérifier")
        self.assertIn("21.70 CHF", motif)

    def test_meme_un_centime_de_difference_est_signale(self):
        self.qr["montant"] = "1568.94"
        self.assertIn("0.01 CHF", self.verifier_facture()[1])

    def test_refuse_ttc_recopie_du_qr_si_incoherent(self):
        self.qr["montant"] = "2932.65"
        self.facture.update(ht="2733.00", tva="221.37", ttc="2932.65")
        self.assertIn("HT + TVA", self.verifier_facture()[1])
        self.qr["montant"] = "1469.10"
        self.facture.update(ht="1359.00", tva="110.08", ttc="1469.10")
        self.assertEqual(self.verifier_facture(), ("ok", ""))

    def test_champs_manquants_incoherents_et_types_invalides(self):
        for cle, valeur in [("numero", " "), ("date", "2026-02-30"), ("fournisseur", None),
                            ("ttc", "NaN"), ("tva", "0.1x"), ("ht", "1.234"), ("ttc", True)]:
            with self.subTest(cle=cle):
                donnees = dict(self.donnees, facture=dict(self.facture, **{cle: valeur}))
                self.assertEqual(controler("facture", donnees)[0], "à vérifier")

    def test_erreurs_qr(self):
        self.donnees["qr"] = None
        self.assertIn("QR", self.verifier_facture()[1])
        self.donnees["qr"] = dict(self.qr, reference=None)
        self.assertIn("référence", self.verifier_facture()[1].lower())

    def test_chaque_ligne_offre_est_controlee(self):
        ligne = {"designation": "Pose", "quantite": "1.5", "prix": "12.00"}
        offre = {"fournisseur": "Artisan", "date": "2026-11-10", "validite": "30 jours", "lignes": [ligne]}
        self.assertEqual(controler("offre", {"offre": offre}), ("ok", ""))
        offre["lignes"].append(dict(ligne, prix=None))
        self.assertIn("ligne 2", controler("offre", {"offre": offre})[1].lower())
        offre["lignes"] = []
        self.assertEqual(controler("offre", {"offre": offre})[0], "à vérifier")

    def test_autre_et_incertain(self):
        self.assertEqual(controler("autre", {}), ("ok", ""))
        self.assertEqual(controler("incertain", {}), ("à vérifier", "À trier à la main"))

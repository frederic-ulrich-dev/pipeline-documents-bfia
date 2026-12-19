import os
import unittest
from zipfile import ZipFile

from lecture import lire_texte
from lecture_lignes import expliquer


ENTETE = "Désignation Qté Prix unit. CHF Montant CHF"


def zones(*textes):
    return [{"id": str(i), "texte": t, "page": 1, "type": "texte", "rect": [0, i, 10, 1]}
            for i, t in enumerate(textes)]


class LectureLignesTest(unittest.TestCase):
    def test_groupes_de_chiffres_et_deductions(self):
        texte = zones(ENTETE, "Volets des chambres 201 à 208 8 245.00 1’960.00",
                      "Pose par heure 1,5 220,00 330,00", "Reprise 1 −400.00 -400.00",
                      "Total HT CHF 1 890,00", "TVA 8,1 % 153,09", "Total TTC 2'043.10")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertIn("208", texte[1]["detail"])
        self.assertIn("8 × 245.00", texte[1]["detail"])
        self.assertIn("1.5 × 220.00", texte[2]["detail"])
        self.assertEqual(texte[1]["article"], {"designation": "Volets des chambres 201 à 208",
                                              "quantite": "8", "prix": "245.00"})
        self.assertEqual(texte[2]["article"], {"designation": "Pose par heure",
                                              "quantite": "1.5", "prix": "220.00"})
        self.assertEqual(texte[3]["article"], {"designation": "Reprise", "quantite": "1", "prix": "-400.00"})
        self.assertIn("déduction", texte[3]["titre"].lower())
        self.assertIn("400.00", texte[4]["detail"])
        self.assertEqual([z.get("nombre") for z in texte],
                         [None, None, None, None, "1890.00", "153.09", "2043.10"])
        self.assertTrue(all(z["etat"] == "controle" for z in texte[1:]))
        self.assertIn("0.01 CHF", texte[-1]["detail"])

    def test_nombres_suisses_espaces_et_sans_centimes(self):
        texte = zones(ENTETE, "Fourniture de matériel 2 1 300,00 2 600,00", "Rabais 1 -100.– -100.–",
                      "Total hors TVA 2 500,00")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertIn("2 ×", texte[1]["detail"])
        self.assertEqual(texte[1]["article"]["prix"], "1300.00")
        self.assertEqual(texte[-1]["nombre"], "2500.00")
        self.assertEqual(texte[-1]["etat"], "controle")

    def test_allemand_et_delai_a_partir_de_la_date(self):
        texte = zones("Rechnung Nr. X-123", "Datum 04.12.2026", "Zahlbar innert 30 Tagen",
                      "Bezeichnung Menge Preis CHF Betrag CHF", "Bohnen, 1 kg 30 32.00 960.00",
                      "Total exkl. MWST 960.00", "MWST 8.1 % 77.76", "TOTAL ZU BEZAHLEN 1'037.76")
        self.assertEqual(expliquer(texte, "facture"), [])
        self.assertEqual(texte[0]["valeur"], "X-123")
        self.assertEqual(texte[1]["champ"], "date")
        self.assertIn("03.01.2027", texte[2]["detail"])
        self.assertEqual(texte[-1]["etat"], "controle")

    def test_echeance_sans_inventer_de_date(self):
        texte = zones("Date 14.02.2027", "Échéance à réception",
                      "Le montant n’est pas imprimé dans la section paiement : merci de reporter le total.")
        self.assertEqual(expliquer(texte, "facture"), [])
        self.assertIn("réception", texte[1]["valeur"])
        self.assertNotIn("2027", texte[1]["detail"])
        self.assertEqual(texte[2]["champ"], "consigne")

    def test_erreurs_certaines_localisees(self):
        texte = zones(ENTETE, "Projet 2 100.00 200.01", "Total HT 205.00",
                      "TVA 16.61", "Total TTC 221.65")
        problemes = expliquer(texte, "facture")
        self.assertEqual(len(problemes), 3)
        for index in [1, 2, 4]:
            self.assertEqual(texte[index]["etat"], "anomalie")
            self.assertTrue(texte[index]["action"])
        for ecart in ["0.01 CHF", "4.99 CHF", "0.04 CHF"]:
            self.assertIn(ecart, " ".join(problemes))

    def test_ne_conclut_pas_si_le_tableau_est_incomplet(self):
        texte = zones(ENTETE, "Pose 2 50.00 100.00", "Matériel sur devis", "Total HT 200.00")
        original = dict(texte[2])
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertEqual(texte[2], original)
        self.assertNotEqual(texte[-1]["etat"], "controle")

    def test_lignes_filtrees_ne_creent_pas_de_fausse_anomalie(self):
        for contenu, attributs in [("Référence A 1 20.00 20.00", {}),
                                   ("A" * 501, {}), ("", {}), ("QR", {"type": "qr"}),
                                   ("Information masquée", {"champ": "coordonnees"})]:
            with self.subTest(contenu=contenu[:10]):
                texte = zones(ENTETE, "Projet 2 150.00 300.00", contenu, "Total HT 320.00")
                texte[2].update(attributs)
                original = dict(texte[2])
                self.assertEqual(expliquer(texte, "offre"), [])
                self.assertEqual(texte[2], original)
                self.assertEqual(texte[3]["etat"], "incertain")
                self.assertIn("incomplète", texte[3]["detail"])

    def test_lecture_incomplete_quand_toutes_les_lignes_sont_filtrees(self):
        texte = zones(ENTETE, "Référence A 1 20.00 20.00", "Total HT 20.00")
        self.assertEqual(expliquer(texte, "facture"), [])
        self.assertEqual(texte[-1]["etat"], "incertain")

    def test_totaux_ttc_contradictoires_sans_autre_montant(self):
        texte = zones("Total TTC 120.00", "TOTAL 140.00")
        problemes = expliquer(texte, "offre")
        self.assertEqual(len(problemes), 1)
        self.assertIn("TTC", problemes[0])
        for zone in texte:
            self.assertEqual(zone["etat"], "incertain")
            self.assertTrue(zone["action"])
            self.assertIn("120.00", zone["detail"])
            self.assertIn("140.00", zone["detail"])

    def test_repetition_du_meme_total_ne_declenche_pas_d_alerte(self):
        texte = zones("Total TTC 120.00", "TOTAL CHF 120,00")
        self.assertEqual(expliquer(texte, "offre"), [])

    def test_reprise_explique_le_total_meme_si_elle_precede_une_autre_ligne(self):
        texte = zones(ENTETE, "Matériel 1 120.00 120.00", "Reprise 1 -20.00 -20.00",
                      "Pose 1 15.00 15.00", "Total HT 115.00")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertIn("135.00 CHF", texte[2]["detail"])
        self.assertIn("115.00 CHF", texte[2]["detail"])

    def test_plusieurs_taux_ne_sont_pas_confondus(self):
        texte = zones("Total HT 100.00", "TVA 2.6 % 1.30", "TVA 8.1 % 4.05", "TOTAL 105.35")
        self.assertEqual(expliquer(texte, "facture"), [])
        self.assertTrue(all(z["etat"] != "anomalie" for z in texte))

    def test_zones_intactes_et_non_commerciales(self):
        texte = zones("Adresse inconnue", "Total TTC 800.00", "Date 05.04.2026",
                      "Objet IBAN manquant", "1 2 3 4", "Complément 4 5 6",
                      "Compte 1 200.00 200.00")
        texte[1]["type"] = "qr"
        texte[2]["champ"] = "déjà lu"
        originales = [dict(z) for z in texte]
        self.assertEqual(expliquer(texte, "incertain"), [])
        self.assertEqual(texte, originales)

    def test_echeance_et_donnees_d_offre(self):
        texte = zones("Offre n° Z-55", "Date : 14.05.2027", "Valable jusqu’au 18.06.2027",
                      "Objet : Nouveau matériel", "Délai de livraison : 3 semaines dès la commande.",
                      "Conditions : 40 % à la commande, solde à 30 jours.",
                      "Garantie : 24 mois pièces et main-d’œuvre.", "Licence renouvelable chaque année.")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertEqual([z["champ"] for z in texte], ["numero", "date", "validite", "objet",
                                                        "delai", "conditions", "garantie", "renouvellement"])
        self.assertIn("18.06.2027", texte[2]["valeur"])
        self.assertIn("40 %", texte[5]["valeur"])

    def test_allemand_clauses(self):
        texte = zones("Angebot Nr. ABC-45", "Gültig bis 18.05.2027", "Lieferfrist: sechs Wochen",
                      "Zahlungsbedingungen: 20 % bei Bestellung", "Garantie: 2 Jahre")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertEqual([z["champ"] for z in texte],
                         ["numero", "validite", "delai", "conditions", "garantie"])

    def test_ne_presume_pas_une_devise_ni_un_ttc(self):
        texte = zones("Offre n° OS-1", "Désignation Qté Prix unit. EUR Montant EUR",
                      "Pose 1 88.00 88.00", "Total HT 88.00", "Total TTC 95.13")
        self.assertEqual(expliquer(texte, "offre"), [])
        self.assertTrue(all("nombre" not in z and "CHF" not in z.get("detail", "") for z in texte))
        lettre = zones("Invitation", "Total 350.00")
        self.assertEqual(expliquer(lettre, "autre"), [])
        self.assertNotIn("champ", lettre[-1])

    def test_ecarte_un_prix_distinct_de_la_cotisation(self):
        texte = zones("Participation CHF 30.–. La cotisation annuelle (CHF 420.–) sera facturée plus tard.")
        self.assertEqual(expliquer(texte, "autre"), [])
        self.assertEqual(texte[0]["valeur"], "420.00 CHF")

    def test_ignore_le_bulletin_et_garde_les_pages_suivantes(self):
        texte = zones("Section paiement", "Échéance 20 jours", "Total TTC 0.00", "Date 20.02.2028")
        texte[-1]["page"] = 2
        self.assertEqual(expliquer(texte, "facture"), [])
        self.assertEqual([z.get("champ") for z in texte], [None, None, None, "date"])

    def test_courrier_et_montant_futur(self):
        texte = zones("Invitation", "Date 02.01.2027", "Nous vous invitons à notre séminaire,",
                      "le mercredi 17 février 2027 à 18 h 30, à la salle communale de Monthey.",
                      "La participation est offerte. La cotisation 2027 (CHF 350.–) vous sera facturée en mars.",
                      "Merci de vous inscrire avant le 8 février.")
        self.assertEqual(expliquer(texte, "autre"), [])
        self.assertEqual(texte[3]["champ"], "evenement")
        self.assertIn("18 h 30", texte[3]["valeur"])
        self.assertIn("Monthey", texte[3]["valeur"] + texte[3]["detail"])
        self.assertEqual(texte[4]["champ"], "cotisation")
        self.assertIn("350", texte[4]["valeur"])
        self.assertIn("offerte", texte[4]["detail"])
        self.assertIn("mars", texte[4]["detail"])
        self.assertEqual(texte[5]["champ"], "inscription")
        self.assertIn("avant le 8 février", texte[5]["valeur"])

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour les huit documents du cours")
    def test_lecture_du_lot_reel(self):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            noms = sorted(n for n in lot.namelist() if n.lower().endswith(".pdf"))
            self.assertEqual(len(noms), 8)
            for index, nom in enumerate(noms):
                with self.subTest(document=index + 1):
                    texte = zones(*lire_texte(lot.read(nom)).splitlines())
                    nature = ["facture"] * 5 + ["offre"] * 2 + ["autre"]
                    self.assertEqual(expliquer(texte, nature[index]), [])
                    champs = [z.get("champ") for z in texte]
                    self.assertIn("date", champs)
                    if index < 7:
                        self.assertEqual(champs.count("ligne"), [4, 3, 3, 3, 3, 4, 4][index])
                        for cle in ("ht", "tva", "ttc"):
                            self.assertEqual(texte[champs.index(cle)]["etat"], "controle")
                        if index >= 5:
                            for cle in ("objet", "validite", "delai", "conditions"):
                                self.assertIn(cle, champs)
                        if index == 5:
                            reprise = next(z for z in texte if z.get("titre") == "Déduction")
                            self.assertIn("10’830.00 CHF", reprise["detail"])
                            self.assertIn("10’430.00 CHF", reprise["detail"])
                    else:
                        for cle in ("evenement", "cotisation", "inscription"):
                            self.assertIn(cle, champs)
                        self.assertNotIn("ttc", champs)

import os
import unittest
from copy import deepcopy
from zipfile import ZipFile

from destinataire import verifier_destinataire
from lecture import Document
from reperage import inventorier


NOM = "Hôtel Les Mélèzes SA"
RUE = "Route de la Fin 12"
VILLE = "1874 Champéry"
ADRESSE = [NOM, "Comptabilité", RUE, VILLE]
EXTRAIT = {"nom": NOM, "rue": "Route de la Fin", "numero": "12", "npa": "1874", "localite": "Champéry"}


def bloc(lignes, x=0.57, y=0.12, page=1, prefixe="b"):
    return [
        {"id": f"{prefixe}{i}", "type": "texte", "texte": ligne, "page": page,
         "rect": [x, y + i * 0.02, 0.28, 0.012]}
        for i, ligne in enumerate(lignes)
    ]


class DestinataireTest(unittest.TestCase):
    def test_reference_sans_confondre_fournisseur_et_bulletin(self):
        emetteur = bloc(["Artisan SA", "Rue de la Gare 2, 1000 Lausanne"], x=0.08, y=0.035, prefixe="e")
        bulletin = bloc(["Payable par", NOM, "Route de la Fin 19", VILLE], y=0.74, prefixe="p")
        zones = emetteur + bloc(ADRESSE) + bulletin
        copie = deepcopy(zones)
        resultat = verifier_destinataire(zones)
        self.assertEqual(resultat["etat"], "controle")
        self.assertEqual(resultat["titre"], "Destinataire conforme")
        self.assertEqual(resultat["ids"], ["b0", "b1", "b2", "b3"])
        for item in (NOM, RUE, VILLE):
            self.assertIn(item, resultat["valeur"])
            self.assertIn(item, resultat["attendu"])
        self.assertTrue(resultat["detail"])
        self.assertEqual(zones, copie)

    def test_variantes_typographiques_compte_facultatif_et_retours(self):
        for lignes in ([NOM, RUE, VILLE],
                       ["   HOTEL  LES", "MELEZES  SA", "route de", "la FIN   12", "1874", "CHAMPERY"],
                       ["Facturé à : HÔTEL LES MÉLÈZES SA, Route de la Fin 12, 1874 Champéry"],
                       ["Adresse de facturation", NOM, "c/o Comptabilité", RUE, VILLE],
                       ["Client", NOM, "Comptabilite\u0301", RUE, VILLE],
                       ["Rechnungsadresse", NOM, "COMPTABILITE", RUE, "CH-1874 Champéry"]):
            with self.subTest(lignes=lignes):
                self.assertEqual(verifier_destinataire(bloc(lignes))["etat"], "controle")

    def test_verifie_les_cinq_champs(self):
        for i, remplacement, champ in [(0, "Hôtel de la Forêt SA", "nom"), (2, "Route de la Fin 14", "numéro"),
                                       (2, "Rue du Centre 12", "rue"), (3, "1890 Champéry", "npa"),
                                       (3, "1874 Monthey", "localité")]:
            with self.subTest(champ=champ):
                adresse = ADRESSE.copy()
                adresse[i] = remplacement
                resultat = verifier_destinataire(bloc(adresse), EXTRAIT)
                self.assertEqual(resultat["etat"], "anomalie")
                self.assertEqual(resultat["titre"], "Destinataire différent")
                self.assertIn(champ, resultat["detail"].lower())
                self.assertIn(remplacement, resultat["valeur"])
                self.assertTrue(resultat["action"])

    def test_numero_different_sans_comptabilite_et_nom_modifie(self):
        for ligne in ([NOM, "Route de la Fin 12A", VILLE], ["Les Mélèzes Sàrl", RUE, VILLE]):
            with self.subTest(ligne=ligne):
                self.assertEqual(verifier_destinataire(bloc(ligne))["etat"], "anomalie")

    def test_aucune_preuve_de_facturation(self):
        for lignes in ([], ["Comptabilité", RUE, VILLE], ["Fournisseur", *ADRESSE],
                       ["Adresse de livraison", *ADRESSE],
                       ["Livrer à : " + NOM, RUE, VILLE], ["Payable par", *ADRESSE],
                       ["Zahlbar durch", *ADRESSE], ["Expéditeur", *ADRESSE],
                       ["Entreprise SA", "Chemin du Midi 2", "1000 Lausanne"]):
            with self.subTest(lignes=lignes):
                resultat = verifier_destinataire(bloc(lignes, x=0.08), EXTRAIT)
                self.assertEqual(resultat["etat"], "incertain")
                self.assertEqual(resultat["titre"], "Destinataire à confirmer")
                self.assertEqual(resultat["ids"], [])
                self.assertTrue(resultat["action"])

    def test_pas_de_fusion_entre_qr_pages_et_colonnes(self):
        debut = bloc([NOM, "Comptabilité"])
        for fin in (bloc([RUE, VILLE], page=2), bloc([RUE, VILLE], x=0.05, y=0.16),
                    [dict(z, type="qr") for z in bloc([RUE, VILLE], y=0.16)]):
            resultat = verifier_destinataire(debut + fin, EXTRAIT)
            self.assertEqual(resultat["etat"], "incertain")
        self.assertEqual(verifier_destinataire(bloc([NOM, RUE, VILLE], y=0.78))["etat"], "incertain")

    def test_cibles_contradictoires_et_doublon(self):
        premiere = bloc(["Adresse de facturation", *ADRESSE])
        seconde = bloc(["Adresse de facturation", NOM, "Route de la Fin 14", VILLE], page=2, prefixe="p")
        resultat = verifier_destinataire(premiere + seconde)
        self.assertEqual(resultat["etat"], "incertain")
        self.assertEqual(resultat["ids"], [])
        copie = bloc(ADRESSE, page=2, prefixe="p")
        self.assertEqual(verifier_destinataire(bloc(ADRESSE) + copie)["etat"], "controle")

    def test_preference_facturation_dans_deux_colonnes(self):
        livraison = bloc(["Livraison", *ADRESSE], x=0.05, prefixe="l")
        facture = bloc(["Adresse de facturation", NOM, "Route de la Fin 14", VILLE])
        zones = sorted(livraison + facture, key=lambda z: z["rect"][1])
        resultat = verifier_destinataire(zones)
        self.assertEqual(resultat["etat"], "anomalie")
        self.assertEqual(resultat["ids"], ["b1", "b2", "b3"])

    def test_entete_fournisseur_sans_etiquette_dans_la_meme_colonne(self):
        fournisseur = ["Ateliers SA", "Rue des Fleurs 8, 1000 Lausanne"]
        resultat = verifier_destinataire(bloc(fournisseur + ADRESSE))
        self.assertEqual(resultat["etat"], "controle")
        self.assertEqual(resultat["ids"], ["b2", "b3", "b4", "b5"])

    def test_coordonnees_du_client_hors_adresse(self):
        resultat = verifier_destinataire(bloc(ADRESSE + ["Client n° 123", "Commande 23"]))
        self.assertEqual(resultat["etat"], "controle")

    def test_ambiguite_si_les_deux_roles_partagent_une_ligne(self):
        lignes = ["Adresse de facturation    Adresse de livraison", NOM, RUE, VILLE]
        self.assertEqual(verifier_destinataire(bloc(lignes))["etat"], "incertain")

    def test_incomplet_ou_desaccord_avec_le_modele(self):
        self.assertEqual(verifier_destinataire(bloc([NOM, VILLE]), EXTRAIT)["etat"], "incertain")
        conflit = verifier_destinataire(bloc(ADRESSE), dict(EXTRAIT, numero="14"))
        self.assertEqual(conflit["etat"], "incertain")
        self.assertIn("numéro", conflit["detail"].lower())
        for extrait in (dict(EXTRAIT, nom="Hotel Les Melezes SA"), dict(EXTRAIT, rue=None), {}):
            self.assertEqual(verifier_destinataire(bloc(ADRESSE), extrait)["etat"], "controle")

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour les huit documents du cours")
    def test_documents_du_cours(self):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            fichiers = [n for n in lot.namelist() if n.lower().endswith(".pdf")]
            self.assertEqual(len(fichiers), 8)
            for i, nom in enumerate(sorted(fichiers), 1):
                with self.subTest(document=i):
                    doc = Document.ouvrir("piece.pdf", lot.read(nom))
                    zones = [dict(z, page=p["numero"]) for p in inventorier(doc.pdf) for z in p["zones"]]
                    resultat = verifier_destinataire(zones)
                    self.assertEqual(resultat["etat"], "controle")
                    self.assertEqual([z["texte"] for z in zones if z["id"] in resultat["ids"]], ADRESSE)

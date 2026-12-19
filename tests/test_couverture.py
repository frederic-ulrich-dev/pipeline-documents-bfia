import unittest

from couverture import mesurer


def page(*etats, alerte=""):
    return {"zones": [{"id": str(i), "etat": etat} for i, etat in enumerate(etats)],
            "avertissement": alerte}


class CouvertureTest(unittest.TestCase):
    def test_une_anomalie_expliquee_compte_mais_pas_une_interpretation_incertaine(self):
        bilan = mesurer([page(*["controle"] * 4, "anomalie"),
                         page("description", "description", "incertain", "inconnu", "inconnu")])
        self.assertEqual((bilan["analysees"], bilan["total"], bilan["pourcentage"]), (7, 10, 70))
        self.assertEqual(bilan["etats"], {"controle": 4, "description": 2, "anomalie": 1,
                                          "incertain": 1, "inconnu": 2})

    def test_scan_ou_inventaire_interrompu_limite_le_bilan_du_document_entier(self):
        for pages in ([], [page()], [page("description"), page(alerte="Scan")],
                      [page("controle", alerte="Inventaire limité")], [page("controle"), page()]):
            self.assertIsNone(mesurer(pages)["pourcentage"])

    def test_aucun_arrondi_a_cent_si_une_zone_manque(self):
        self.assertEqual(mesurer([page(*["description"] * 201, "incertain")])["pourcentage"], 99)
        self.assertEqual(mesurer([page("anomalie")])["pourcentage"], 100)
        self.assertEqual(mesurer([{"zones": [{"texte": "brut"}]}])["etats"]["inconnu"], 1)

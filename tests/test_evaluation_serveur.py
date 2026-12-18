import json
import secrets
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

import evaluation
from app import creer_serveur
from test_evaluation import REFERENCES, fiche_05, fiche_06


class EvaluationServeurTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.serveur = creer_serveur(0)
        cls.port = cls.serveur.server_port
        cls.thread = threading.Thread(target=cls.serveur.serve_forever, daemon=True)
        cls.thread.start()
        cls.dossier = tempfile.TemporaryDirectory()
        cls.references = Path(cls.dossier.name) / "references.json"
        cls.references.write_text(json.dumps(REFERENCES, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        cls.thread.join()
        cls.dossier.cleanup()

    def requete(self, route, corps=None, entetes=None, methode="POST"):
        connexion = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            base = {}
            if methode == "POST":
                base = {"Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json"}
                if isinstance(corps, (dict, list)):
                    corps = json.dumps(corps).encode()
            connexion.request(methode, route, corps, base | (entetes or {}))
            reponse = connexion.getresponse()
            self.assertEqual(reponse.getheader("Cache-Control"), "no-store")
            return reponse.status, reponse.read()
        finally:
            connexion.close()

    def lot(self):
        return {"justesse": {"05.pdf": fiche_05(), "06.pdf": fiche_06()},
                "stabilite": [fiche_05() for _ in range(10)]}

    def test_interface_du_bonus_servie(self):
        statut, page = self.requete("/", methode="GET")
        self.assertEqual(statut, 200)
        for repere in ('id="tester"', 'id="evaluation"', 'id="evaluation-depart"', "/evaluation.js"):
            self.assertIn(repere, page.decode(), repere)
        for chemin in ("/evaluation.js", "/evaluation.css"):
            self.assertEqual(self.requete(chemin, methode="GET")[0], 200, chemin)
        self.assertEqual(self.requete("/references/references.json", methode="GET")[0], 404)

    @patch("app.Modele")
    def test_plan_sans_cle_ni_modele(self, modele):
        with patch.object(evaluation, "REFERENCES", self.references):
            statut, contenu = self.requete("/api/evaluation", methode="GET")
        self.assertEqual(statut, 200)
        plan = json.loads(contenu)
        self.assertTrue(plan["pret"])
        self.assertEqual(plan["appels"], 24)
        self.assertNotIn("attendu", contenu.decode())
        self.assertNotIn("2954.35", contenu.decode())
        modele.assert_not_called()
        statut, contenu = self.requete("/api/evaluation", methode="GET", entetes={"Host": "autre.example"})
        self.assertEqual(statut, 403)

    @patch("app.Modele")
    def test_bilan_sans_cle_ni_modele(self, modele):
        with patch.object(evaluation, "REFERENCES", self.references):
            statut, contenu = self.requete("/api/evaluation/bilan", self.lot())
        self.assertEqual(statut, 200, contenu)
        resultat = json.loads(contenu)
        self.assertEqual(resultat["justesse"]["justes"], resultat["justesse"]["total"])
        self.assertEqual(resultat["stabilite"]["identiques"], 10)
        modele.assert_not_called()

    def test_bilan_refuse_les_requetes_douteuses(self):
        route = "/api/evaluation/bilan"
        with patch.object(evaluation, "REFERENCES", self.references):
            for entetes in ({"Origin": "https://autre.invalid"}, {"Origin": ""}, {"Host": "autre.example"}):
                self.assertEqual(self.requete(route, self.lot(), entetes)[0], 403)
            self.assertEqual(self.requete(route, self.lot(), {"Content-Type": "application/pdf"})[0], 415)
            self.assertEqual(self.requete(route, b"{", {})[0], 400)
            trop = {"Content-Length": str(evaluation.TAILLE_BILAN + 1)}
            self.assertEqual(self.requete(route, b"{}", trop)[0], 413)
            self.assertEqual(self.requete(route, {"justesse": {}, "stabilite": []})[0], 422)
            with patch.object(self.serveur, "autoriser", return_value=False):
                self.assertEqual(self.requete(route, self.lot())[0], 429)

    def test_bilan_refuse_des_references_incompletes(self):
        incomplet = json.loads(json.dumps(REFERENCES))
        incomplet["documents"]["05.pdf"]["facture"]["ttc"] = evaluation.A_REMPLIR
        chemin = Path(self.dossier.name) / "incomplet.json"
        chemin.write_text(json.dumps(incomplet, ensure_ascii=False), encoding="utf-8")
        with patch.object(evaluation, "REFERENCES", chemin):
            self.assertFalse(json.loads(self.requete("/api/evaluation", methode="GET")[1])["pret"])
            statut, contenu = self.requete("/api/evaluation/bilan", self.lot())
        self.assertEqual(statut, 422)
        self.assertIn("compléter", json.loads(contenu)["erreur"])

    def test_aucune_cle_dans_les_reponses(self):
        cle = "sk-" + secrets.token_hex(20)
        with patch.object(evaluation, "REFERENCES", self.references):
            _, contenu = self.requete("/api/evaluation/bilan", self.lot(), {"Authorization": "Bearer " + cle})
        self.assertNotIn(cle, contenu.decode())


if __name__ == "__main__":
    unittest.main()

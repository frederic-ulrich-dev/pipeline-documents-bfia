import json
import os
import secrets
import stat
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

import coffre
from app import creer_serveur
from test_lecture import pdf_vide


class CoffreTest(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        racine = Path(self.dossier.name)
        self.coffre, self.maitre = racine / "projet" / ".env.chiffre", racine / "config" / "cle-maitre"
        self.cle = "sk-test-" + secrets.token_hex(16)

    def tearDown(self):
        self.dossier.cleanup()

    def test_aller_retour_sans_cle_en_clair(self):
        self.assertIsNone(coffre.lire_cle(self.coffre, self.maitre))
        self.assertEqual(coffre.etat(self.coffre, self.maitre), "absente")
        coffre.enregistrer(self.cle, self.coffre, self.maitre)
        self.assertEqual(coffre.lire_cle(self.coffre, self.maitre), self.cle)
        self.assertEqual(coffre.etat(self.coffre, self.maitre), "enregistree")
        self.assertNotIn(self.cle.encode(), self.coffre.read_bytes())

    # Windows ignore les droits Unix (600, 700) : le dossier du profil y est déjà réservé à son propriétaire.
    @unittest.skipIf(os.name == "nt", "droits de fichiers Unix")
    def test_fichiers_lisibles_par_le_seul_proprietaire(self):
        coffre.enregistrer(self.cle, self.coffre, self.maitre)
        for fichier in (self.coffre, self.maitre):
            self.assertEqual(stat.S_IMODE(fichier.stat().st_mode), 0o600, fichier)
        self.assertEqual(stat.S_IMODE(self.maitre.parent.stat().st_mode), 0o700)

    def test_nouvelle_cle_garde_la_meme_cle_maitre(self):
        coffre.enregistrer(self.cle, self.coffre, self.maitre)
        maitre = self.maitre.read_bytes()
        coffre.enregistrer(self.cle + "b", self.coffre, self.maitre)
        self.assertEqual(self.maitre.read_bytes(), maitre)
        self.assertEqual(coffre.lire_cle(self.coffre, self.maitre), self.cle + "b")

    def test_cle_maitre_absente_differente_ou_coffre_abime(self):
        coffre.enregistrer(self.cle, self.coffre, self.maitre)
        autre = self.maitre.with_name("autre")
        coffre.enregistrer("sk-autre-cle", self.coffre.with_name("autre-coffre"), autre)
        for maitre in (self.maitre.with_name("absente"), autre):
            with self.subTest(maitre=maitre.name), self.assertRaises(coffre.CoffreInvalide) as erreur:
                coffre.lire_cle(self.coffre, maitre)
            self.assertNotIn(self.cle, str(erreur.exception))
        self.coffre.write_bytes(b"abime")
        self.assertEqual(coffre.etat(self.coffre, self.maitre), "illisible")

    def test_cle_invalide_refusee(self):
        for cle in ("", "court", "avec espace dedans", "x" * 513):
            with self.assertRaises(ValueError):
                coffre.enregistrer(cle, self.coffre, self.maitre)
        self.assertFalse(self.coffre.exists())

    def test_ligne_de_commande_ne_montre_jamais_la_cle(self):
        environnement = {"BFIA_COFFRE": str(self.coffre), "BFIA_CLE_MAITRE": str(self.maitre)}
        with patch.dict(os.environ, environnement), patch("getpass.getpass", return_value=self.cle), \
                patch("builtins.print") as afficher:
            coffre.principal(["enregistrer"])
            coffre.principal(["etat"])
            self.assertEqual(coffre.lire_cle(), self.cle)
            coffre.principal(["supprimer"])
            self.assertFalse(self.coffre.exists())
        sortie = " ".join(str(appel) for appel in afficher.call_args_list)
        self.assertIn("Clé enregistrée et lisible.", sortie)
        self.assertNotIn(self.cle, sortie)


class ServeurAvecCoffreTest(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        racine = Path(self.dossier.name)
        self.cle = "sk-test-" + secrets.token_hex(16)
        self.environnement = patch.dict(os.environ, {"BFIA_COFFRE": str(racine / ".env.chiffre"),
                                                     "BFIA_CLE_MAITRE": str(racine / "cle-maitre"),
                                                     "BFIA_DONNEES": str(racine / "donnees")})
        self.environnement.start()
        self.serveur = creer_serveur(0)
        self.thread = threading.Thread(target=self.serveur.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.serveur.shutdown()
        self.serveur.server_close()
        self.thread.join()
        self.environnement.stop()
        self.dossier.cleanup()

    def requete(self, route, entetes=None, methode="POST"):
        port = self.serveur.server_port
        connexion = HTTPConnection("127.0.0.1", port, timeout=5)
        base = {}
        if methode == "POST":
            base = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/pdf",
                    "X-Fichier": "piece.pdf", "X-Type": "autre"}
        try:
            connexion.request(methode, route, pdf_vide() if methode == "POST" else None, base | (entetes or {}))
            reponse = connexion.getresponse()
            return reponse.status, reponse.read().decode()
        finally:
            connexion.close()

    @patch("app.Modele")
    def test_sans_coffre_la_cle_est_demandee(self, modele):
        self.assertEqual(json.loads(self.requete("/api/session", methode="GET")[1]), {"cle": "absente"})
        self.assertEqual(self.requete("/api/traiter")[0], 401)
        modele.assert_not_called()

    @patch("app.Modele")
    def test_le_coffre_remplace_la_cle_collee(self, modele):
        coffre.enregistrer(self.cle)
        statut, session = self.requete("/api/session", methode="GET")
        self.assertEqual((statut, json.loads(session)), (200, {"cle": "enregistree"}))
        self.assertNotIn(self.cle, session)
        self.assertEqual(self.requete("/api/traiter")[0], 200)
        self.assertEqual(modele.call_args.args[0], self.cle)

    @patch("app.Modele")
    def test_une_cle_collee_passe_avant_le_coffre(self, modele):
        coffre.enregistrer(self.cle)
        collee = "sk-collee-" + secrets.token_hex(8)
        self.assertEqual(self.requete("/api/traiter", {"Authorization": "Bearer " + collee})[0], 200)
        self.assertEqual(modele.call_args.args[0], collee)

    @patch("app.Modele")
    def test_coffre_illisible_signale_sans_appel(self, modele):
        coffre.enregistrer(self.cle)
        Path(os.environ["BFIA_CLE_MAITRE"]).write_bytes(b"autre")
        self.assertEqual(json.loads(self.requete("/api/session", methode="GET")[1]), {"cle": "illisible"})
        statut, corps = self.requete("/api/traiter")
        self.assertEqual(statut, 500)
        self.assertIn("coffre", corps)
        self.assertNotIn(self.cle, corps)
        modele.assert_not_called()


if __name__ == "__main__":
    unittest.main()

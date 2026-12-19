import base64
import io
import json
import os
import re
import secrets
import tempfile
import threading
import unittest
from collections import deque
from http.client import HTTPConnection
from unittest.mock import patch
from zipfile import ZipFile

from app import creer_serveur
from lot import MAX_DOCUMENTS
from modele import ErreurModele, Modele
from test_lecture import pdf_vide


class ServeurTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Jamais le vrai coffre de la machine pendant les tests : aucun appel payant possible.
        cls.dossier_donnees = tempfile.TemporaryDirectory()
        cls.sans_coffre = patch.dict("os.environ", {"BFIA_COFFRE": "/nonexistent/.env.chiffre",
                                                     "BFIA_DONNEES": cls.dossier_donnees.name})
        cls.sans_coffre.start()
        cls.serveur = creer_serveur(0)
        cls.port = cls.serveur.server_port
        cls.thread = threading.Thread(target=cls.serveur.serve_forever, daemon=True)
        cls.thread.start()
        cls.pdf = pdf_vide()

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        cls.thread.join()
        cls.sans_coffre.stop()
        cls.dossier_donnees.cleanup()

    def requete(self, route="/api/apercu", corps=None, entetes=None, methode="POST"):
        connexion = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            base = {}
            if methode == "POST":
                base = {"Origin": f"http://127.0.0.1:{self.port}",
                        "Content-Type": "application/pdf", "X-Fichier": "pi%C3%A8ce.pdf"}
                if corps is None:
                    corps = self.pdf
            connexion.request(methode, route, corps, base | (entetes or {}))
            rep = connexion.getresponse()
            self.assertEqual(rep.getheader("Cache-Control"), "no-store")
            return rep.status, rep.read()
        finally:
            connexion.close()

    def test_interface_et_liste_fermee(self):
        statut, page = self.requete("/", methode="GET")
        self.assertEqual(statut, 200)
        self.assertIn("Les Mélèzes", page.decode())
        for chemin in ("/style.css", "/session.js", "/ecran.js", "/fiche.js", "/alpes.svg", "/sapin.svg",
                       "/presentation.css", "/presentation.js", "/lecteur.css", "/lecteur.js"):
            self.assertEqual(self.requete(chemin, methode="GET")[0], 200, chemin)
        for route in ("/README.md", "/app.py", "/../tests", "/.git/HEAD", "/%2e%2e/app.py"):
            self.assertEqual(self.requete(route, methode="GET")[0], 404)

    @patch("app.Modele")
    def test_lecteur_et_rendu_hors_ligne(self, modele):
        statut, contenu = self.requete(entetes={"X-Lecteur": "1"})
        self.assertEqual(statut, 200)
        lecteur = json.loads(contenu)["lecture"]
        self.assertIsNone(lecteur["couverture"]["pourcentage"])
        self.assertIn("scan", lecteur["pages"][0]["avertissement"])
        for numero in ("0", "-1", "3.5", "11", "x", ""):
            self.assertEqual(self.requete("/api/page", b"", {"X-Page": numero})[0], 400)
        self.assertEqual(self.requete("/api/page", entetes={"X-Page": "2"})[0], 422)
        statut, contenu = self.requete("/api/page", pdf_vide(2), {"X-Page": "2"})
        self.assertEqual(statut, 200)
        self.assertTrue(contenu.startswith(b"\x89PNG"))
        self.assertEqual(self.requete("/api/page", b"", {"Origin": "null", "X-Page": "1"})[0], 403)
        modele.assert_not_called()

    @patch("app.Modele")
    def test_lecteur_avec_traitement_courrier(self, modele):
        modele.return_value.extraire.return_value = {"objet": "Prochaine assemblée", "annotations": []}
        entetes = {"Authorization": "Bearer " + secrets.token_hex(20), "X-Type": "autre", "X-Lecteur": "1"}
        statut, contenu = self.requete("/api/traiter", entetes=entetes)
        self.assertEqual(statut, 200)
        fiche = json.loads(contenu)
        self.assertIn("lecture", fiche)
        self.assertEqual(fiche["statut"], "à vérifier")
        modele.return_value.extraire.assert_called_once()

    def test_acces_aux_ressources_du_lecteur(self):
        for route in ("/lecteur.js", "/lecteur.css"):
            self.assertEqual(self.requete(route, methode="GET")[0], 200)

    @unittest.skipUnless(os.environ.get("LOT_PDF"), "Définir LOT_PDF pour le courrier")
    @patch("app.Modele")
    def test_invitation_et_annotation_rattachee_au_pdf(self, modele):
        with ZipFile(os.environ["LOT_PDF"]) as lot:
            pdf = lot.read(next(n for n in lot.namelist() if n.startswith("08-")))
        modele.return_value.trier.return_value = "autre", .94
        modele.return_value.extraire.return_value = {
            "objet": "Apéritif de fin d’année", "action": "S’inscrire", "echeance": "avant le 10 décembre",
            "annotations": [{"page": 1, "extrait": "Chères et chers membres", "titre": "Public invité",
                             "explication": "La rencontre s’adresse aux membres de l’association."}],
        }
        entetes = {"Authorization": "Bearer " + secrets.token_hex(20), "X-Lecteur": "1"}
        statut, contenu = self.requete("/api/traiter", pdf, entetes)
        self.assertEqual(statut, 200)
        fiche = json.loads(contenu)
        self.assertEqual(fiche["statut"], "ok")
        self.assertTrue(fiche["lecture"]["modele"])
        self.assertEqual(fiche["lecture"]["non_liees"], 0)
        zones = fiche["lecture"]["pages"][0]["zones"]
        self.assertTrue(any(z["titre"] == "Public invité" and z["etat"] == "description" for z in zones))
        modele.return_value.trier.assert_called_once()
        modele.return_value.extraire.assert_called_once()

    def test_guide_accessible_sans_document_ni_cle(self):
        with patch("app.Modele") as modele:
            statut, page = self.requete("/", methode="GET")
            self.assertEqual(statut, 200)
            identifiants = re.findall(r'\sid="([^"]+)"', page.decode())
            self.assertEqual([nom for nom in set(identifiants) if identifiants.count(nom) > 1], [])
            for repere in ("Débutant", "Moyen", "Expert", "Manuel", "Logiciel sans IA", "Logiciel + IA",
                           "Technique", "Simplifié", "Détaillé", "Texte", "BPMN"):
                self.assertIn(repere, page.decode(), repere)
            for chemin in ("/guide.css", "/guide.js", "/bpmn.js", "/processus.js"):
                self.assertEqual(self.requete(chemin, methode="GET")[0], 200, chemin)
            self.assertEqual(self.requete("/interface/guide.js", methode="GET")[0], 404)
            modele.assert_not_called()

    def test_comparaison_du_lot_sans_duree_presumee(self):
        statut, page = self.requete("/", methode="GET")
        self.assertEqual(statut, 200)
        guide = page.decode()
        for repere in ('id="bpmn"', "8 PDF un par un", "1 lot", "Suivre la facture 05",
                       "Estimer le temps gagné", "Où vont les données", 'id="retrait"'):
            self.assertIn(repere, guide, repere)
        for mode in ("manuel", "sans", "avec"):
            champ = re.search(fr'<input\b[^>]*id="minutes-{mode}"[^>]*>', guide)
            self.assertIsNotNone(champ, mode)
            self.assertNotIn("value=", champ.group())

    def test_import_archive_limite_aux_pdf(self):
        def importer(noms):
            tampon = io.BytesIO()
            with ZipFile(tampon, "w") as archive:
                for nom in noms:
                    archive.writestr(nom, self.pdf)
            return self.requete("/api/lot", tampon.getvalue(), {"Content-Type": "application/zip"})

        code, donnees = importer(["dossier/01.pdf", "autre.txt"])
        self.assertEqual(code, 200)
        lot = json.loads(donnees)["fichiers"]
        self.assertEqual([item["nom"] for item in lot], ["01.pdf"])
        self.assertEqual(base64.b64decode(lot[0]["contenu"]), self.pdf)
        for noms in (["../autre.pdf"], ["autre.txt"], [f"{i}.pdf" for i in range(201)]):
            self.assertEqual(importer(noms)[0], 422)

    def test_apercus_du_lot_sans_modifier_la_limite_des_traitements(self):
        for route, limite in (("/api/apercu", MAX_DOCUMENTS), ("/api/traiter", 30), ("/api/page", 60)):
            with self.subTest(route=route), patch.dict(self.serveur.requetes, {route: deque()}):
                for numero in range(limite):
                    self.assertTrue(self.serveur.autoriser(route), numero + 1)
                self.assertFalse(self.serveur.autoriser(route))

    def test_origine_et_validation(self):
        for entetes in ({"Origin": "https://autre.invalid"}, {"Host": "invalide.example"},
                        {"Origin": "null"}, {"Origin": ""}):
            self.assertEqual(self.requete(corps=b"", entetes=entetes)[0], 403)
        self.assertEqual(self.requete(corps=b"", entetes={"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.requete(corps=b"---")[0], 422)
        self.assertEqual(self.requete(corps=b"", entetes={"Content-Length": "99999999"})[0], 413)
        self.assertEqual(self.requete("/api/traiter", corps=b"", entetes={"Content-Length": "1"})[0], 401)

    @patch("app.Modele")
    def test_apercu_local_sans_modele_et_traitement_manuel(self, modele):
        statut, contenu = self.requete()
        self.assertEqual(statut, 200)
        self.assertIsNone(json.loads(contenu)["qr"])
        modele.assert_not_called()
        entetes = {"Authorization": "Bearer " + secrets.token_hex(20), "X-Type": "autre"}
        statut, contenu = self.requete("/api/traiter", entetes=entetes)
        self.assertEqual(statut, 200)
        self.assertEqual(json.loads(contenu)["fichier"], "pièce.pdf")
        self.assertTrue(json.loads(contenu)["manuel"])
        modele.return_value.trier.assert_not_called()

    @patch("app.Modele")
    def test_refus_limite_a_une_piece(self, modele):
        reponse = {"status": "completed", "output": [
            {"type": "message", "content": [{"type": "refusal"}]}]}
        modele.return_value = Modele("", lambda *args: reponse)
        entetes = {"Authorization": "Bearer " + secrets.token_hex(20), "X-Type": "offre"}
        statut, resultat = self.requete("/api/traiter", entetes=entetes)
        self.assertEqual(statut, 422)
        self.assertIn("refusée", json.loads(resultat)["erreur"])

    @patch("app.Modele")
    def test_erreur_de_service_et_limite(self, modele):
        entetes = {"Authorization": "Bearer " + secrets.token_hex(20), "X-Type": "offre"}
        modele.return_value.extraire.side_effect = ErreurModele("Extraction indisponible", 429)
        statut, contenu = self.requete("/api/traiter", entetes=entetes)
        self.assertEqual(statut, 429)
        self.assertEqual(json.loads(contenu)["erreur"], "Extraction indisponible")
        with patch.object(self.serveur, "autoriser", return_value=False):
            self.assertEqual(self.requete()[0], 429)

import json
import os
import secrets
import sqlite3
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

import consommation
from app import creer_serveur
from consommation import Journal, Mesure, lire_usage, rapport
from modele import ErreurModele, Modele


USAGE_RESPONSES = {"input_tokens": 2000, "input_tokens_details": {"cached_tokens": 500},
                   "output_tokens": 300, "output_tokens_details": {"reasoning_tokens": 120}}


def reponse_extraction(usage=USAGE_RESPONSES):
    sortie = {"fournisseur": "Menuiserie", "date": "2026-12-07", "numero": "MB-1207",
              "ht": "2733.00", "tva": "221.37", "ttc": "2954.35"}
    return {"status": "completed", "usage": usage, "output": [{"type": "message", "content": [
        {"type": "output_text", "text": json.dumps(sortie)}]}]}


class ConsommationTest(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.base = Path(self.dossier.name) / "consommation.db"
        self.journal = Journal(self.base)

    def tearDown(self):
        self.dossier.cleanup()

    def tarif(self, modele="gpt-6-luna", entree="2", cache="0.5", sortie="8", depuis="2026-01-01"):
        consommation.ajouter_tarif(modele, entree, cache, sortie, "USD", "https://exemple.invalid/prix",
                                   depuis=depuis, chemin=self.base)

    def test_lire_usage_des_deux_formats_sans_inventer(self):
        self.assertEqual(lire_usage(USAGE_RESPONSES), {"jetons_entree": 2000, "jetons_cache": 500,
                                                       "jetons_ecriture_30m": None, "jetons_ecriture_12h": None,
                                                       "jetons_sortie": 300, "jetons_raisonnement": 120})
        chat = {"prompt_tokens": 40, "completion_tokens": 3, "prompt_tokens_details": {"cached_tokens": 0}}
        self.assertEqual(lire_usage(chat)["jetons_entree"], 40)
        self.assertEqual(lire_usage(chat)["jetons_sortie"], 3)
        self.assertIsNone(lire_usage(chat)["jetons_raisonnement"])
        for absent in (None, {}, {"input_tokens": "beaucoup"}, {"input_tokens": -5}, "texte"):
            self.assertIsNone(lire_usage(absent)["jetons_entree"], absent)

    def test_cout_au_tarif_du_jour_avec_cache(self):
        self.tarif()
        mesure = Mesure(lambda *args: reponse_extraction(), self.journal, document="abc")
        Modele("sk-test", mesure).extraire(type("Doc", (), {"pdf": b"%PDF-"})(), "facture")
        # (2000 - 500) × 2 + 500 × 0.5 + 300 × 8 = 5 650 par million
        self.assertEqual(mesure.resume()["cout"], "0.005650")
        self.assertEqual(mesure.resume()["devise"], "USD")
        self.assertEqual(mesure.resume()["jetons_raisonnement"], 120)
        self.assertEqual(mesure.appels[0]["operation"], "extraction")
        self.assertEqual(mesure.appels[0]["modele"], "gpt-6-luna")

    def test_ecritures_en_cache_au_prix_d_ecriture(self):
        # Réponse réelle de l'extraction de la facture 05 (19.12.2026), reprise telle quelle.
        usage = {"input_tokens": 3611, "input_tokens_details": {"cache_write_tokens": 3608,
                 "cache_write_tokens_details": {"ttl_12h_tokens": 0, "ttl_30m_tokens": 3608}, "cached_tokens": 0},
                 "output_tokens": 122, "output_tokens_details": {"reasoning_tokens": 58}, "total_tokens": 3733}
        self.assertEqual((lire_usage(usage)["jetons_ecriture_30m"], lire_usage(usage)["jetons_ecriture_12h"]),
                         (3608, 0))
        sans_detail = {"input_tokens": 100, "input_tokens_details": {"cache_write_tokens": 80}, "output_tokens": 1}
        self.assertEqual(lire_usage(sans_detail)["jetons_ecriture_30m"], 80)
        consommation.ajouter_tarif("gpt-6-luna", "0.10", "0.01", "0.50", "USD", "https://exemple.invalid",
                                   depuis="2026-01-01", chemin=self.base, ecriture_30m="0.125", ecriture_12h="0.25")
        mesure = Mesure(lambda *args: reponse_extraction(usage), self.journal, document="05")
        Modele("sk-test", mesure).extraire(type("Doc", (), {"pdf": b"%PDF-"})(), "facture")
        # 3 × 0,10 + 3 608 × 0,125 + 122 × 0,50 = 512,3 par million
        self.assertEqual(mesure.resume()["cout"], "0.000512")
        self.assertEqual(rapport(chemin=self.base)["lignes"][0]["jetons_ecriture"], 3608)

    def test_sans_prix_d_ecriture_l_ecriture_coute_l_entree(self):
        self.tarif(entree="1", cache="0.1", sortie="0")
        usage = {"input_tokens": 1_000_000, "input_tokens_details": {"cache_write_tokens": 1_000_000},
                 "output_tokens": 0}
        mesure = Mesure(lambda *args: reponse_extraction(usage), self.journal)
        Modele("sk-test", mesure).extraire(type("Doc", (), {"pdf": b"%PDF-"})(), "facture")
        self.assertEqual(mesure.resume()["cout"], "1.000000")

    def test_migration_d_une_base_version_1(self):
        ancienne = sqlite3.connect(self.base)
        ancienne.executescript(consommation.SCHEMA)
        ancienne.execute("PRAGMA user_version = 1")
        brut = json.dumps({"input_tokens": 50, "input_tokens_details": {"cache_write_tokens": 40,
                           "cache_write_tokens_details": {"ttl_12h_tokens": 10}}, "output_tokens": 5})
        ancienne.execute("INSERT INTO appels_modele (date, profil, fournisseur, modele, operation, statut, duree, "
                         "jetons_entree, jetons_cache, jetons_sortie, usage_brut) VALUES ('2026-12-19T10:00:00+00:00', "
                         "'defaut', 'openai', 'm', 'extraction', 200, 1, 50, 0, 5, ?)", (brut,))
        ancienne.execute("INSERT INTO tarifs (fournisseur, modele, entree, cache, sortie, devise, depuis, source) "
                         "VALUES ('openai', 'm', '1', '0.1', '2', 'USD', '2026-01-01', 's')")
        ancienne.commit()
        ancienne.close()
        with consommation.ouvrir(self.base) as base:
            self.assertEqual(base.execute("PRAGMA user_version").fetchone()[0], 2)
            ligne = base.execute("SELECT jetons_ecriture_30m, jetons_ecriture_12h FROM appels_modele").fetchone()
            self.assertEqual(tuple(ligne), (30, 10))
            self.assertIsNone(base.execute("SELECT ecriture_30m FROM tarifs").fetchone()[0])
        base.close()
        self.assertEqual(rapport(chemin=self.base)["total"]["cout"], "0.000060")

    def test_rien_du_document_ni_de_la_cle_dans_la_base(self):
        cle = "sk-secret-" + secrets.token_hex(8)
        mesure = Mesure(lambda *args: reponse_extraction(), self.journal, document="empreinte")
        Modele(cle, mesure).extraire(type("Doc", (), {"pdf": b"%PDF-contenu-prive"})(), "facture")
        brut = self.base.read_bytes() + b"".join(p.read_bytes() for p in self.base.parent.glob("*-wal"))
        for secret in (cle.encode(), b"contenu-prive", b"MB-1207", b"Menuiserie"):
            self.assertNotIn(secret, brut, secret)

    def test_erreur_notee_puis_relancee(self):
        def refus(*args):
            raise ErreurModele("Tri (429) · Limite", 429)
        mesure = Mesure(refus, self.journal)
        with self.assertRaises(ErreurModele):
            Modele("sk-test", mesure).trier("Facture")
        self.assertEqual(mesure.appels[0]["statut"], 429)
        self.assertEqual(mesure.appels[0]["operation"], "tri")
        self.assertEqual(rapport(chemin=self.base)["lignes"][0]["erreurs"], 1)
        # Un appel en erreur, sans jetons, n'a pas de coût : « — », pas « 0 ».
        self.assertIsNone(rapport(chemin=self.base)["lignes"][0]["cout"])
        self.assertIsNone(rapport(chemin=self.base)["total"]["cout"])

    def test_journal_en_panne_ne_bloque_pas(self):
        mesure = Mesure(lambda *args: reponse_extraction(), Journal("/nonexistent/dossier/interdit.db"))
        with patch("builtins.print"):
            fiche = Modele("sk-test", mesure).extraire(type("Doc", (), {"pdf": b"%PDF-"})(), "facture")
        self.assertEqual(fiche["numero"], "MB-1207")
        self.assertIsNone(mesure.resume()["cout"])

    def test_rapport_tarifs_dates_et_appels_sans_tarif(self):
        self.tarif(depuis="2026-01-01")
        with consommation.ouvrir(self.base) as base:
            for jour, document in (("2026-06-01", "a"), ("2026-12-01", "a"), ("2026-12-02", "b")):
                base.execute("INSERT INTO appels_modele (date, document, profil, fournisseur, modele, operation, "
                             "statut, duree, jetons_entree, jetons_cache, jetons_sortie) VALUES "
                             "(?, ?, 'defaut', 'openai', 'gpt-6-luna', 'tri', 200, 1.0, 1000000, 0, 0)",
                             (jour + "T10:00:00+00:00", document))
            base.execute("INSERT INTO appels_modele (date, document, profil, fournisseur, modele, operation, "
                         "statut, duree, jetons_entree, jetons_cache, jetons_sortie) VALUES "
                         "('2026-12-03T10:00:00+00:00', 'c', 'defaut', 'openai', 'autre-modele', 'tri', 200, "
                         "1.0, 10, 0, 0)")
        base.close()
        self.tarif(entree="4", depuis="2026-12-01")
        donnees = rapport(chemin=self.base)
        # 1 M de jetons à 2 USD (juin) + 2 × 1 M à 4 USD (décembre) ; « autre-modele » n'a pas de tarif.
        self.assertEqual(donnees["total"]["cout"], "10.000000")
        self.assertEqual(donnees["sans_tarif"], 1)
        self.assertEqual(donnees["total"]["documents"], 3)
        self.assertEqual(donnees["total"]["cout_moyen_document"], "3.333333")
        self.assertEqual(rapport("2026-12-01", chemin=self.base)["total"]["appels"], 3)
        self.assertEqual(rapport(chemin=Path(self.dossier.name) / "vide.db")["lignes"], [])

    def test_ligne_de_commande(self):
        with patch.dict(os.environ, {"BFIA_DONNEES": self.dossier.name}), patch("builtins.print") as afficher:
            consommation.principal(["tarif", "--modele", "gpt-6-luna", "--entree", "1.25", "--cache", "0.125",
                                    "--sortie", "10", "--devise", "usd", "--source", "https://exemple.invalid"])
            consommation.principal(["tarifs"])
            consommation.principal(["rapport"])
        sortie = " ".join(str(appel) for appel in afficher.call_args_list)
        self.assertIn("gpt-6-luna", sortie)
        self.assertIn("Aucun appel enregistré.", sortie)
        with self.assertRaises(SystemExit), patch("sys.stderr"):
            consommation.principal(["tarif", "--modele", "x", "--entree", "-1", "--cache", "0", "--sortie", "0",
                                    "--devise", "USD", "--source", "s"])


class ServeurConsommationTest(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.environnement = patch.dict(os.environ, {"BFIA_DONNEES": self.dossier.name,
                                                     "BFIA_COFFRE": "/nonexistent/.env.chiffre"})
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

    def requete(self, route, methode="GET", corps=None, entetes=None):
        port = self.serveur.server_port
        connexion = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connexion.request(methode, route, corps, {"Host": f"127.0.0.1:{port}"} | (entetes or {}))
            reponse = connexion.getresponse()
            return reponse.status, json.loads(reponse.read())
        finally:
            connexion.close()

    def test_traitement_mesure_et_rapport(self):
        from test_lecture import pdf_vide
        port = self.serveur.server_port
        consommation.ajouter_tarif("gpt-6-luna", "2", "0.5", "8", "USD", "https://exemple.invalid",
                                   depuis="2026-01-01")
        with patch("modele.envoyer", side_effect=lambda *a: reponse_extraction()), \
                patch("app.envoyer", side_effect=lambda *a: reponse_extraction()):
            statut, fiche = self.requete("/api/traiter", "POST", pdf_vide(), {
                "Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/pdf",
                "X-Fichier": "piece.pdf", "X-Type": "facture", "Authorization": "Bearer sk-" + "t" * 20})
        self.assertEqual(statut, 200)
        self.assertEqual(fiche["consommation"]["appels"], 1)
        self.assertEqual(fiche["consommation"]["cout"], "0.005650")
        statut, resume = self.requete("/api/consommation")
        self.assertEqual(statut, 200)
        self.assertEqual(resume["total"]["documents"], 1)
        self.assertEqual(resume["lignes"][0]["operation"], "extraction")

    def test_rapport_vide_sans_base(self):
        self.assertEqual(self.requete("/api/consommation"), (200, {"lignes": [], "total": None,
                                                                    "sans_tarif": 0, "depuis": None}))

    def test_lecture_locale_et_extraction_mesuree_sur_la_meme_fiche(self):
        from test_lecture import pdf_vide
        from test_modele_lecteur import exemple, reponse

        pdf = pdf_vide()
        entetes = {"Origin": f"http://127.0.0.1:{self.serveur.server_port}",
                   "Content-Type": "application/pdf", "X-Fichier": "courrier.pdf", "X-Lecteur": "1"}
        resultat = reponse(exemple("autre")) | {"usage": USAGE_RESPONSES}

        def repondre(*_):
            return resultat

        def modele_simule(cle, poster=repondre):
            return Modele(cle, poster)

        with patch("app.Modele", side_effect=modele_simule) as modele, \
                patch("app.envoyer", side_effect=repondre) as appel:
            code, apercu = self.requete("/api/apercu", "POST", pdf, entetes)
            self.assertEqual(code, 200)
            self.assertIn("couverture", apercu["lecture"])
            self.assertNotIn("consommation", apercu)
            modele.assert_not_called()
            self.assertIsNone(self.requete("/api/consommation")[1]["total"])

            traitement = entetes | {"X-Type": "autre", "Authorization": "Bearer " + secrets.token_hex(20)}
            code, fiche = self.requete("/api/traiter", "POST", pdf, traitement)
            self.assertEqual(code, 200)
            self.assertTrue(fiche["lecture"]["modele"])
            self.assertEqual(fiche["consommation"]["appels"], 1)
            self.assertEqual(fiche["consommation"]["jetons_entree"], USAGE_RESPONSES["input_tokens"])
            self.assertEqual(appel.call_args.args[0], "responses")
            self.assertEqual(self.requete("/api/consommation")[1]["total"]["appels"], 1)


if __name__ == "__main__":
    unittest.main()

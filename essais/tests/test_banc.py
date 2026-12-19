import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from commun import FAUSSE_CLE, PosteurErreur, PosteurParfait, dossier_temporaire, lot
import banc


class BancTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier, cls.attendu = lot()

    def setUp(self):
        self.resultats = dossier_temporaire(self) / "sortie" / "resultats.jsonl"
        reseau = patch("modele.HTTPSConnection", side_effect=AssertionError("Aucun appel réseau dans les tests"))
        reseau.start()
        self.addCleanup(reseau.stop)
        self.parfait = PosteurParfait(self.dossier, self.attendu)

    def lancer(self, poster, limite=5, **options):
        return banc.lancer(self.dossier, self.resultats, FAUSSE_CLE, limite, poster=poster,
                           afficher=lambda *_: None, **options)

    def lignes(self):
        return [json.loads(l) for l in self.resultats.read_text(encoding="utf-8").splitlines()]

    def principal(self, arguments, **options):
        options.setdefault("lire_coffre", lambda: None)
        console = io.StringIO()
        base = ["--lot", str(self.dossier), "--resultats", str(self.resultats)]
        with redirect_stdout(console):
            code = banc.principal(base + arguments, **options)
        return code, console.getvalue()

    def test_cle_jamais_ecrite_ni_affichee(self):
        fuite = PosteurErreur(self.parfait, 500, {3}, "Erreur simulée qui recopie la clé {cle}")
        with patch.dict(os.environ, {"OPENAI_API_KEY": FAUSSE_CLE}):
            code, console = self.principal(["--limite", "6", "--oui"], poster=fuite)
        self.assertEqual(code, 0)
        contenu = self.resultats.read_text(encoding="utf-8")
        self.assertNotIn(FAUSSE_CLE, contenu)
        self.assertNotIn(FAUSSE_CLE, console)
        self.assertIn("***", contenu)
        self.assertTrue(self.parfait.appels)
        self.assertTrue(all(cle == FAUSSE_CLE for _, cle in self.parfait.appels))
        for ligne in self.lignes():
            for appel in ligne["appels"]:
                self.assertLessEqual(set(appel), {"operation", "duree", "statut", "usage"})

    def test_cle_demandee_sans_echo_si_absente(self):
        saisie = Mock(return_value=FAUSSE_CLE)
        with patch.dict(os.environ):
            os.environ.pop("OPENAI_API_KEY", None)
            code, console = self.principal(["--limite", "2", "--oui"], poster=self.parfait, saisir_cle=saisie)
        self.assertEqual(code, 0)
        saisie.assert_called_once()
        self.assertNotIn(FAUSSE_CLE, console)

    def test_cle_du_coffre_sans_saisie(self):
        saisie, coffre = Mock(return_value=""), Mock(return_value=FAUSSE_CLE)
        with patch.dict(os.environ):
            os.environ.pop("OPENAI_API_KEY", None)
            code, console = self.principal(["--limite", "2", "--oui"], poster=self.parfait,
                                           saisir_cle=saisie, lire_coffre=coffre)
        self.assertEqual(code, 0)
        coffre.assert_called_once()
        saisie.assert_not_called()
        self.assertIn("coffre chiffré", console)
        self.assertNotIn(FAUSSE_CLE, console)

    def test_coffre_illisible_bascule_sur_la_saisie(self):
        saisie = Mock(return_value=FAUSSE_CLE)
        coffre = Mock(side_effect=banc.CoffreInvalide("Le coffre de la clé ne s’ouvre pas."))
        with patch.dict(os.environ):
            os.environ.pop("OPENAI_API_KEY", None)
            code, console = self.principal(["--limite", "2", "--oui"], poster=self.parfait,
                                           saisir_cle=saisie, lire_coffre=coffre)
        self.assertEqual(code, 0)
        saisie.assert_called_once()
        self.assertIn("ne s’ouvre pas", console)

    def test_confirmation_refusee_sans_appel(self):
        saisie, coffre = Mock(return_value=FAUSSE_CLE), Mock(return_value=FAUSSE_CLE)
        code, console = self.principal(["--limite", "20"], poster=self.parfait, demander=Mock(return_value="n"),
                                       saisir_cle=saisie, lire_coffre=coffre)
        self.assertEqual(code, 0)
        maximum = 2 * sum(d["genre"] != "scan" for d in self.attendu["documents"][:20])
        self.assertIn(f"Au plus {maximum} appels", console)
        self.assertIn("Abandon", console)
        self.assertEqual(self.parfait.appels, [])
        saisie.assert_not_called()
        coffre.assert_not_called()
        self.assertFalse(self.resultats.exists())

    def test_reprise_sans_nouvel_appel(self):
        self.lancer(self.parfait)
        premiers = len(self.parfait.appels)
        self.assertGreater(premiers, 0)
        self.assertEqual(self.lancer(self.parfait)["traites"], 0)
        self.assertEqual(len(self.parfait.appels), premiers)
        self.assertEqual(self.lancer(self.parfait, limite=8)["traites"], 3)
        self.assertEqual(len(self.lignes()), 8)

    def test_401_arrete_tout_de_suite(self):
        refus = PosteurErreur(self.parfait, 401)
        bilan = self.lancer(refus, limite=10)
        self.assertIn("401", bilan["arret"])
        self.assertEqual(bilan["traites"], 1)
        self.assertEqual(refus.numero, 1)
        self.assertEqual(banc.deja_faits(self.resultats), set())

    def test_429_reessaie_puis_arrete_proprement(self):
        attentes = []
        bilan = self.lancer(PosteurErreur(self.parfait, 429), limite=10, attendre=attentes.append)
        self.assertEqual(attentes, list(banc.ATTENTES_429))
        self.assertIn("429", bilan["arret"])
        self.assertEqual(bilan["traites"], 1)

    def test_429_passager(self):
        attentes = []
        bilan = self.lancer(PosteurErreur(self.parfait, 429, {1}), limite=3, attendre=attentes.append)
        self.assertEqual(attentes, [banc.ATTENTES_429[0]])
        self.assertEqual((bilan["erreurs"], bilan["arret"]), (0, None))
        self.assertEqual(self.lignes()[0]["appels"][0]["statut"], 429)

    def test_autre_erreur_notee_et_banc_continue(self):
        bilan = self.lancer(PosteurErreur(self.parfait, 502, {1}), limite=4)
        self.assertEqual((bilan["traites"], bilan["erreurs"], bilan["arret"]), (4, 1, None))
        self.assertEqual(len(banc.deja_faits(self.resultats)), 3)
        self.assertEqual(self.lancer(self.parfait, limite=4)["traites"], 1)

    def test_usage_et_durees_enregistres(self):
        self.lancer(self.parfait, limite=3)
        ligne = next(l for l in self.lignes() if len(l["appels"]) == 2)
        self.assertEqual([a["operation"] for a in ligne["appels"]], ["decisions", "responses"])
        self.assertEqual(ligne["appels"][1]["usage"]["input_tokens"], 3000)
        self.assertTrue(all(a["duree"] >= 0 for a in ligne["appels"]))
        self.assertIn("fiche", ligne)
        contenu = self.resultats.read_text(encoding="utf-8")
        for interdit in ("Authorization", "file_data", "Bearer", "instructions"):
            self.assertNotIn(interdit, contenu)

    def test_paralleles_donne_les_memes_fiches(self):
        self.lancer(self.parfait, limite=12, paralleles=3)
        fiches = {l["fichier"]: l["fiche"] for l in self.lignes()}
        self.assertEqual(len(fiches), 12)
        sequentiel = dossier_temporaire(self) / "seq.jsonl"
        banc.lancer(self.dossier, sequentiel, FAUSSE_CLE, 12, poster=self.parfait, afficher=lambda *_: None)
        attendues = {json.loads(l)["fichier"]: json.loads(l)["fiche"] for l in sequentiel.read_text().splitlines()}
        self.assertEqual(fiches, attendues)

    def test_paralleles_limite_a_trois(self):
        with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            with patch("sys.stderr", io.StringIO()):
                banc.principal(["--paralleles", "4"])


if __name__ == "__main__":
    unittest.main()

"""Outils partagés des tests hors ligne : lot généré une fois par exécution et API simulée."""

import atexit
import base64
import hashlib
import json
import shutil
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ESSAIS = Path(__file__).resolve().parents[1]
for chemin in (ESSAIS, ESSAIS.parent):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

import generer_lot  # noqa: E402
from lecture import Document  # noqa: E402
from modele import ErreurModele  # noqa: E402

GRAINE = 2026
FAUSSE_CLE = "sk-essai-FAUSSE-CLE-0123456789"
USAGE_TRI = {"input_tokens": 1000, "output_tokens": 12, "total_tokens": 1012}
USAGE_EXTRACTION = {"input_tokens": 3000, "output_tokens": 150, "total_tokens": 3150,
                    "input_tokens_details": {"cached_tokens": 0}}
_LOT = {}


def lot():
    """Génère les 200 documents une seule fois dans un dossier temporaire."""
    if not _LOT:
        dossier = Path(tempfile.mkdtemp(prefix="essais-lot-"))
        atexit.register(shutil.rmtree, dossier, True)
        _LOT.update(dossier=dossier, attendu=generer_lot.generer(dossier, GRAINE))
    return _LOT["dossier"], _LOT["attendu"]


def dossier_temporaire(test):
    dossier = Path(tempfile.mkdtemp(prefix="essais-"))
    test.addCleanup(shutil.rmtree, dossier, True)
    return dossier


def reponse_extraction(piece):
    contenu = [{"type": "output_text", "text": json.dumps(piece)}]
    return {"status": "completed", "usage": dict(USAGE_EXTRACTION),
            "output": [{"type": "reasoning"}, {"type": "message", "content": contenu}]}


class PosteurParfait:
    """Tient le rôle de l'API : type attendu avec une confiance de 0.99 et champs du corrigé."""

    def __init__(self, dossier, attendu):
        self.par_empreinte = {d["empreinte"]: d for d in attendu["documents"]}
        self.par_texte = {}
        for d in attendu["documents"]:
            texte = Document.ouvrir(d["fichier"], (dossier / d["fichier"]).read_bytes()).texte
            if texte.strip():
                self.par_texte[texte] = d
        self.appels = []

    def __call__(self, operation, corps, cle):
        self.appels.append((operation, cle))
        if operation == "decisions":
            document = self.par_texte[corps["input"]]
            return {"answers": [{"type": "choice", "choice": self.choisir(document), "confidence": 0.99}],
                    "usage": dict(USAGE_TRI)}
        fichier = corps["input"][0]["content"][0]["file_data"].split(",", 1)[1]
        document = self.par_empreinte[hashlib.sha256(base64.b64decode(fichier)).hexdigest()]
        return reponse_extraction(self.extraire(document, corps["text"]["format"]["name"]))

    def choisir(self, document):
        return document["types"][0]

    def extraire(self, document, nature):
        return generer_lot.verite(document["champs"][nature])


class PosteurFautif(PosteurParfait):
    """Se trompe exprès : classe les offres comme factures et ajoute un franc au TTC."""

    def choisir(self, document):
        return "facture" if document["types"][0] == "offre" else document["types"][0]

    def extraire(self, document, nature):
        if nature not in document["champs"]:
            return dict.fromkeys(("fournisseur", "date", "numero", "ht", "tva", "ttc"))
        piece = super().extraire(document, nature)
        if nature == "facture" and piece["ttc"]:
            piece["ttc"] = str(Decimal(piece["ttc"]) + 1)
        return piece


class PosteurErreur:
    """Lève une erreur HTTP simulée sur les appels choisis, puis délègue."""

    def __init__(self, suivant, statut, appels=None, message="Service simulé indisponible"):
        self.suivant, self.statut, self.appels, self.message = suivant, statut, appels, message
        self.numero = 0

    def __call__(self, operation, corps, cle):
        self.numero += 1
        if self.appels is None or self.numero in self.appels:
            raise ErreurModele(self.message.format(cle=cle), self.statut)
        return self.suivant(operation, corps, cle)

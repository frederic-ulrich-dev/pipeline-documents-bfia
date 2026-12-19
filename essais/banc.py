"""Banc d'essai : passe les PDF du lot dans le vrai pipeline, avec la clé de l'utilisateur.

    python essais/banc.py --limite 20     pilote sur les 20 premiers documents
    python essais/banc.py                 reprend et termine le lot

Chaque appel peut être facturé. La clé est lue dans OPENAI_API_KEY, sinon dans le coffre chiffré
(coffre.py), sinon saisie sans écho ; elle n'est jamais affichée ni écrite.
Les résultats vont dans essais/sortie/ (ignoré par Git).
"""

import argparse
import getpass
import hashlib
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).resolve().parent
if str(ICI.parent) not in sys.path:
    sys.path.insert(0, str(ICI.parent))

from coffre import CoffreInvalide, lire_cle  # noqa: E402
from lecture import Document, PdfInvalide  # noqa: E402
from modele import MODELE, ErreurModele, Modele, envoyer  # noqa: E402
from pipeline import traiter  # noqa: E402

ATTENTES_429 = (20, 40, 80)
MAX_PARALLELES = 3


class Arret(Exception):
    pass


class Enregistreur:
    """Enveloppe du poster : mesure chaque appel et garde l'objet usage. Ni corps, ni en-têtes, ni clé."""

    def __init__(self, poster, attendre=time.sleep, attentes=ATTENTES_429):
        self.poster, self.attendre, self.attentes = poster, attendre, attentes
        self.appels = []

    def __call__(self, operation, corps, cle):
        for essai in range(len(self.attentes) + 1):
            debut = time.perf_counter()
            try:
                reponse = self.poster(operation, corps, cle)
            except ErreurModele as erreur:
                self.appels.append({"operation": operation, "duree": round(time.perf_counter() - debut, 3),
                                    "statut": erreur.statut})
                if erreur.statut == 401:
                    raise Arret("Clé refusée (401). Banc arrêté : vérifiez la clé puis relancez.") from None
                if erreur.statut == 429 and essai < len(self.attentes):
                    self.attendre(self.attentes[essai])
                    continue
                if erreur.statut == 429:
                    raise Arret("Limite de requêtes ou crédit atteint (429) après plusieurs essais. Banc arrêté "
                                "proprement : relancez plus tard, il reprendra où il s'est arrêté.") from None
                raise
            usage = reponse.get("usage") if isinstance(reponse, dict) else None
            usage = json.loads(json.dumps(usage, default=str)) if usage else None
            self.appels.append({"operation": operation, "duree": round(time.perf_counter() - debut, 3),
                                "statut": 200, "usage": usage})
            return reponse


def empreinte(contenu):
    return hashlib.sha256(contenu).hexdigest()


def liste_documents(lot, limite=None):
    """PDF dans l'ordre d'attendu.json (pilote d'abord), sinon par nom."""
    lot = Path(lot)
    corrige = lot / "attendu.json"
    if corrige.exists():
        noms = [d["fichier"] for d in json.loads(corrige.read_text(encoding="utf-8"))["documents"]]
    else:
        noms = sorted(p.name for p in lot.glob("*.pdf"))
    chemins = [lot / nom for nom in noms if (lot / nom).exists()]
    return chemins[:limite] if limite else chemins


def deja_faits(resultats):
    faits = set()
    chemin = Path(resultats)
    if chemin.exists():
        for texte in chemin.read_text(encoding="utf-8").splitlines():
            try:
                ligne = json.loads(texte)
            except ValueError:
                continue
            if isinstance(ligne, dict) and ligne.get("fiche") and not ligne.get("erreur"):
                faits.add(ligne.get("fichier"))
    return faits


def appels_maximum(chemin):
    """Tri plus extraction ; un PDF sans texte part au tri manuel sans appel."""
    try:
        return 2 if Document.ouvrir(chemin.name, chemin.read_bytes()).texte.strip() else 0
    except PdfInvalide:
        return 0


def traiter_document(chemin, cle, poster, attendre=time.sleep):
    contenu = chemin.read_bytes()
    ligne = {"fichier": chemin.name, "empreinte": empreinte(contenu), "modele": MODELE,
             "horodatage": datetime.now().isoformat(timespec="seconds")}
    enregistreur = Enregistreur(poster, attendre)
    debut = time.perf_counter()
    try:
        ligne["fiche"] = traiter(Document.ouvrir(chemin.name, contenu), Modele(cle, enregistreur))
    except Arret as arret:
        ligne.update(erreur=str(arret), arret=True)
    except (ErreurModele, PdfInvalide) as erreur:
        ligne["erreur"] = str(erreur)
    except Exception as erreur:  # le banc continue sur le document suivant
        ligne["erreur"] = f"{type(erreur).__name__} : {erreur}"
    ligne["duree"] = round(time.perf_counter() - debut, 3)
    ligne["appels"] = enregistreur.appels
    return ligne


def masquer(texte, cle):
    return texte.replace(cle, "***") if cle else texte


def lancer(lot, resultats, cle, limite=None, pause=0.0, paralleles=1, poster=envoyer, attendre=time.sleep,
           afficher=print):
    resultats = Path(resultats)
    resultats.parent.mkdir(parents=True, exist_ok=True)
    faits = deja_faits(resultats)
    a_faire = [c for c in liste_documents(lot, limite) if c.name not in faits]
    verrou, arret = threading.Lock(), threading.Event()
    bilan = {"traites": 0, "erreurs": 0, "appels": 0, "arret": None}

    def un(chemin):
        if arret.is_set():
            return
        ligne = traiter_document(chemin, cle, poster, attendre)
        with verrou:
            with resultats.open("a", encoding="utf-8") as fichier:
                fichier.write(masquer(json.dumps(ligne, ensure_ascii=False), cle) + "\n")
            bilan["traites"] += 1
            bilan["appels"] += len(ligne["appels"])
            if ligne.get("erreur"):
                bilan["erreurs"] += 1
                afficher(masquer(f"{chemin.name} · erreur : {ligne['erreur']}", cle))
            else:
                fiche = ligne["fiche"]
                afficher(f"{chemin.name} · {fiche['type']} · {fiche['statut']} · {ligne['duree']:.1f} s")
            if ligne.get("arret"):
                bilan["arret"] = masquer(ligne["erreur"], cle)
                arret.set()
        if pause and not arret.is_set():
            attendre(pause)

    with ThreadPoolExecutor(max_workers=max(1, min(MAX_PARALLELES, paralleles))) as groupe:
        list(groupe.map(un, a_faire))
    return bilan


def paralleles(valeur):
    nombre = int(valeur)
    if not 1 <= nombre <= MAX_PARALLELES:
        raise argparse.ArgumentTypeError(f"entre 1 et {MAX_PARALLELES}")
    return nombre


def obtenir_cle(lire_coffre, saisir_cle):
    if os.environ.get("OPENAI_API_KEY"):
        return os.environ["OPENAI_API_KEY"]
    try:
        cle = lire_coffre()
    except CoffreInvalide as erreur:
        print(erreur)
        cle = None
    if cle:
        print("Clé lue dans le coffre chiffré.")
        return cle
    return saisir_cle("Clé OpenAI (saisie masquée) : ")


def principal(arguments=None, poster=envoyer, demander=input, saisir_cle=getpass.getpass, lire_coffre=lire_cle):
    parseur = argparse.ArgumentParser(description="Passe le lot dans le vrai pipeline (appels facturés).")
    parseur.add_argument("--lot", default=str(ICI / "lot"))
    parseur.add_argument("--resultats", default=str(ICI / "sortie" / "resultats.jsonl"))
    parseur.add_argument("--limite", type=int, help="Seulement les N premiers documents (pilote : 20)")
    parseur.add_argument("--pause", type=float, default=0.0, help="Secondes d'attente après chaque document")
    parseur.add_argument("--paralleles", type=paralleles, default=1, help="Documents en parallèle (1 à 3)")
    parseur.add_argument("--oui", action="store_true", help="Lancer sans demander de confirmation")
    options = parseur.parse_args(arguments)

    selection = liste_documents(options.lot, options.limite)
    if not selection:
        print(f"Aucun PDF dans {options.lot}. Générez d'abord le lot avec essais/generer_lot.py.")
        return 1
    faits = deja_faits(options.resultats)
    a_faire = [c for c in selection if c.name not in faits]
    maximum = sum(appels_maximum(c) for c in a_faire)
    print(f"{len(selection)} document(s) sélectionné(s), {len(selection) - len(a_faire)} déjà traité(s), "
          f"{len(a_faire)} à traiter.")
    print(f"Au plus {maximum} appels à l'API (tri + extraction, hors nouvel essai après un 429), modèle {MODELE}.")
    print("Chaque appel peut être facturé. Le tri envoie le texte, l'extraction envoie le PDF.")
    if not a_faire:
        print("Rien à faire. Lancez essais/rapport.py pour noter le passage.")
        return 0
    if not options.oui:
        try:
            reponse = demander("Lancer ? (o/N) ")
        except EOFError:
            reponse = ""
        if reponse.strip().lower() not in ("o", "oui"):
            print("Abandon. Aucun appel effectué.")
            return 0
    cle = obtenir_cle(lire_coffre, saisir_cle)
    if not cle.strip():
        print("Aucune clé fournie. Aucun appel effectué.")
        return 1
    bilan = lancer(options.lot, options.resultats, cle.strip(), options.limite, options.pause,
                   options.paralleles, poster)
    print(f"{bilan['traites']} document(s) traité(s), {bilan['erreurs']} erreur(s), {bilan['appels']} appel(s). "
          f"Résultats : {options.resultats}")
    if bilan["arret"]:
        print(bilan["arret"])
        return 2
    print("Notez le passage avec : python essais/rapport.py")
    return 0


if __name__ == "__main__":
    sys.exit(principal())

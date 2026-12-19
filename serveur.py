"""Serveur FastAPI de la boîte de réception (PRD, étape E2).

Même contrat que app.py, route pour route : mêmes adresses, mêmes contrôles (hôte local,
origine des POST, tailles, limites de fréquence), mêmes codes et mêmes messages d'erreur.
L'interface de Fred fonctionne donc sans changement. Les modules du pipeline ne bougent pas.

Pourquoi FastAPI : le serveur de la bibliothèque standard (http.server) n'est pas prévu pour
la production. Les étapes suivantes (comptes, cookies de session, base de données) ont besoin
d'un vrai socle web. app.py reste en place tant que l'équipe n'a pas décidé de le retirer.

    python serveur.py --port 8000      puis http://localhost:8000
"""
import argparse
import hashlib
import io
import json
import re
import socket
import threading
import time
from collections import deque
from email.message import Message
from urllib.parse import unquote

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

# La liste des fichiers publics reste unique tant que app.py existe : un fichier ajouté
# à l'interface (par exemple le lecteur de Fred) est servi par les deux serveurs.
from app import INTERFACE, RESSOURCES
from analyse import preparer
from coffre import CoffreInvalide, etat as etat_coffre, lire_cle
from consommation import Journal, Mesure, rapport as rapport_consommation
from evaluation import TAILLE_BILAN, plan as plan_evaluation, repondre_bilan
from lecture import MAX_OCTETS, MAX_PAGES, Document, PdfInvalide, lire_qr
from lot import ouvrir_lot
from modele import ErreurModele, Modele, envoyer
from pipeline import traiter
from reperage import inventorier, paiement_unique, rendre_page


ENTETES = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; base-uri 'none'; "
                               "form-action 'none'; object-src 'none'; frame-ancestors 'none'",
}
ROUTES_LIMITEES = ("/api/traiter", "/api/apercu", "/api/lot", "/api/page", "/api/evaluation/bilan")


def reponse(code, corps, mime="application/json"):
    if mime == "application/json":
        corps = json.dumps(corps, ensure_ascii=True).encode("utf-8")
    type_mime = mime if mime == "image/png" else mime + "; charset=utf-8"
    return Response(corps, code, headers=ENTETES | {"Content-Type": type_mime})


def erreur(code, message):
    return reponse(code, {"erreur": message})


def chemin_brut(requete):
    """L'adresse telle qu'envoyée, requête comprise, comme self.path dans app.py."""
    chemin = requete.scope.get("raw_path", b"").decode("latin-1") or requete.url.path
    requete_brute = requete.scope.get("query_string", b"")
    return chemin + ("?" + requete_brute.decode("latin-1") if requete_brute else "")


def entetes_classiques(requete):
    """En-têtes au format de la bibliothèque standard (get_content_type, recherche sans casse)."""
    entetes = Message()
    for nom, valeur in requete.headers.items():
        entetes[nom] = valeur
    return entetes


class RequeteBilan:
    """Présente une requête FastAPI comme celle qu'attend evaluation.repondre_bilan."""

    def __init__(self, serveur, chemin, entetes, contenu):
        self.server, self.path, self.headers = serveur, chemin, entetes
        self.rfile = io.BytesIO(contenu)
        self.reponse = erreur(500, "Calcul du bilan interrompu.")

    def erreur(self, code, message):
        self.reponse = erreur(code, message)

    def repondre(self, code, corps):
        self.reponse = reponse(code, corps)


def creer_application(serveur):
    application = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def hote_local(requete):
        port = serveur.server_port
        return requete.headers.get("host") in (f"localhost:{port}", f"127.0.0.1:{port}")

    @application.middleware("http")
    async def entetes_de_securite(requete, suivant):
        resultat = await suivant(requete)
        for nom, valeur in ENTETES.items():
            resultat.headers.setdefault(nom, valeur)
        return resultat

    @application.get("/{chemin:path}")
    async def lire(requete: Request):
        if not hote_local(requete):
            return erreur(403, "Accès local uniquement.")
        chemin = chemin_brut(requete)
        if chemin == "/api/evaluation":
            return reponse(200, plan_evaluation())
        if chemin == "/api/session":
            return reponse(200, {"cle": etat_coffre()})
        if chemin == "/api/consommation":
            return reponse(200, await run_in_threadpool(rapport_consommation))
        if chemin not in RESSOURCES:
            return erreur(404, "Page inconnue.")
        fichier, mime = RESSOURCES[chemin]
        try:
            contenu = (INTERFACE / fichier).read_bytes()
        except OSError:
            return erreur(404, "Fichier de l’interface introuvable.")
        return reponse(200, contenu, mime)

    @application.post("/{chemin:path}")
    async def envoyer_document(requete: Request):
        entetes = entetes_classiques(requete)
        if not hote_local(requete) or entetes.get("Origin") != f"http://{entetes['Host']}":
            return erreur(403, "Origine refusée.")
        chemin = chemin_brut(requete)
        if chemin == "/api/evaluation/bilan":
            return await bilan(requete, chemin, entetes)
        if chemin not in serveur.requetes:
            return erreur(404, "Traitement inconnu.")
        numero = entetes.get("X-Page", "")
        if chemin == "/api/page" and (not re.fullmatch(r"[1-9][0-9]?", numero) or int(numero) > MAX_PAGES):
            return erreur(400, "Numéro de page incorrect.")
        attendu = "application/zip" if chemin == "/api/lot" else "application/pdf"
        if entetes.get_content_type() != attendu:
            return erreur(415, "Format de fichier inattendu.")
        if "Transfer-Encoding" in entetes or len(entetes.get_all("Content-Length", [])) != 1:
            return erreur(400, "Longueur du fichier requise.")
        taille = entetes["Content-Length"]
        if not re.fullmatch(r"[0-9]{1,9}", taille) or not 0 < int(taille) <= MAX_OCTETS:
            return erreur(413, "Fichier vide ou trop volumineux. Limite de 8 Mo.")
        cle = entetes.get("Authorization", "")
        if chemin == "/api/traiter" and not cle:
            # Pas de clé collée dans la page : on prend celle du coffre chiffré (coffre.py).
            try:
                cle = "Bearer " + (lire_cle() or "")
            except CoffreInvalide as probleme:
                return erreur(500, str(probleme))
        if chemin == "/api/traiter" and not re.fullmatch(r"Bearer [!-~]{8,512}", cle):
            return erreur(401, "Renseignez votre clé OpenAI.")
        nature = entetes.get("X-Type")
        if nature not in (None, "facture", "offre", "autre"):
            return erreur(400, "Type de document inconnu.")
        if not serveur.autoriser(chemin) or not serveur.lectures.acquire(blocking=False):
            return erreur(429, "Trop de demandes. Réessayez dans une minute.")
        try:
            contenu = await requete.body()
            if len(contenu) != int(taille):
                return erreur(400, "Transfert du PDF incomplet.")
            if chemin == "/api/page":
                image = await run_in_threadpool(rendre_page, contenu, int(numero))
                return reponse(200, image, "image/png")
            nom = unquote(entetes.get("X-Fichier", ""))
            lecteur = entetes.get("X-Lecteur") == "1"
            resultat = await run_in_threadpool(travailler, chemin, contenu, nom, cle, nature, lecteur)
        except PdfInvalide as probleme:
            return erreur(422, str(probleme))
        except ErreurModele as probleme:
            statut = probleme.statut if probleme.statut in (401, 403, 404, 422, 429) else 502
            return erreur(statut, str(probleme))
        except Exception:
            return erreur(500, "Lecture interrompue. Vérifiez cette pièce avant de réessayer.")
        finally:
            serveur.lectures.release()
        return reponse(200, resultat)

    async def bilan(requete, chemin, entetes):
        taille = entetes.get("Content-Length", "")
        contenu = b""
        # Le corps n'est lu que si sa taille annoncée est acceptable ; sinon repondre_bilan refuse (413).
        if ("Transfer-Encoding" not in entetes and re.fullmatch(r"[0-9]{1,9}", taille)
                and 0 < int(taille) <= TAILLE_BILAN):
            contenu = await requete.body()
        adaptee = RequeteBilan(serveur, chemin, entetes, contenu)
        await run_in_threadpool(repondre_bilan, adaptee)
        return adaptee.reponse

    return application


def travailler(chemin, contenu, nom, cle, nature, lecteur=False):
    """La partie lente (PDF, modèle), exécutée hors de la boucle du serveur."""
    if chemin == "/api/lot":
        return ouvrir_lot(contenu)
    doc = Document.ouvrir(nom, contenu)
    # Mode lecteur (X-Lecteur: 1, lecteur PDF de Fred) : inventaire des zones de chaque page.
    pages = inventorier(contenu) if lecteur else []
    if chemin == "/api/apercu":
        if lecteur:
            return {"texte": doc.texte, "qr": paiement_unique(pages, strict=False), "lecture": preparer(pages)}
        return {"texte": doc.texte, "qr": lire_qr(doc.pdf)}
    # Chaque appel au modèle est noté (jetons, durée, coût) : voir consommation.py.
    mesure = Mesure(envoyer, Journal(), document=hashlib.sha256(contenu).hexdigest())
    resultat = traiter(doc, Modele(cle.removeprefix("Bearer "), mesure), nature, lecteur=lecteur, pages=pages)
    resultat["consommation"] = mesure.resume()
    if lecteur:
        resultat["lecture"] = preparer(pages, resultat)
    return resultat


class Serveur:
    """Démarre FastAPI avec Uvicorn sur 127.0.0.1. Mêmes méthodes que le serveur d'app.py
    (serve_forever, shutdown, server_close, server_port, autoriser), pour les mêmes tests."""

    def __init__(self, port=8000):
        self.acces = threading.Lock()
        self.lectures = threading.BoundedSemaphore(2)
        self.requetes = {route: deque() for route in ROUTES_LIMITEES}
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(("127.0.0.1", port))
        self.socket.listen(128)
        self.server_port = self.socket.getsockname()[1]
        self.arrete = threading.Event()
        configuration = uvicorn.Config(creer_application(self), log_level="warning", access_log=False,
                                       server_header=False, timeout_keep_alive=5, lifespan="off")
        self.uvicorn = uvicorn.Server(configuration)

    def autoriser(self, route):
        with self.acces:
            maintenant = time.monotonic()
            demandes = self.requetes[route]
            while demandes and demandes[0] <= maintenant - 60:
                demandes.popleft()
            if len(demandes) >= (30 if route == "/api/traiter" else 60):
                return False
            demandes.append(maintenant)
            return True

    def serve_forever(self):
        self.arrete.clear()
        try:
            self.uvicorn.run(sockets=[self.socket])
        finally:
            self.arrete.set()

    def shutdown(self):
        self.uvicorn.should_exit = True
        self.arrete.wait(10)

    def server_close(self):
        self.socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        self.server_close()


def creer_serveur(port=8000):
    return Serveur(port)


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description="Boîte de réception (FastAPI)")
    arguments.add_argument("--port", default=8000, type=int)
    with creer_serveur(arguments.parse_args().port) as serveur:
        print(f"Ouvrez http://localhost:{serveur.server_port} · Ctrl+C pour arrêter", flush=True)
        try:
            serveur.serve_forever()
        except KeyboardInterrupt:
            pass

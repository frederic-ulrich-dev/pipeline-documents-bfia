import argparse
import hashlib
import json
import re
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from analyse import preparer
from consommation import Journal, Mesure, rapport as rapport_consommation
from coffre import CoffreInvalide, etat as etat_coffre, lire_cle
from evaluation import plan as plan_evaluation, repondre_bilan
from lecture import MAX_OCTETS, MAX_PAGES, Document, PdfInvalide, lire_qr
from lot import MAX_DOCUMENTS, ouvrir_lot
from modele import ErreurModele, Modele, envoyer
from pipeline import traiter
from reperage import inventorier, paiement_unique, rendre_page


INTERFACE = Path(__file__).parent / "interface"
RESSOURCES = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/session.js": ("session.js", "text/javascript"),
    "/ecran.js": ("ecran.js", "text/javascript"),
    "/fiche.js": ("fiche.js", "text/javascript"),
    "/lecteur.js": ("lecteur.js", "text/javascript"),
    "/lecteur.css": ("lecteur.css", "text/css"),
    "/guide.css": ("guide.css", "text/css"),
    "/guide.js": ("guide.js", "text/javascript"),
    "/processus.js": ("processus.js", "text/javascript"),
    "/bpmn.js": ("bpmn.js", "text/javascript"),
    "/presentation.js": ("presentation.js", "text/javascript"),
    "/presentation.css": ("presentation.css", "text/css"),
    "/alpes.svg": ("alpes.svg", "image/svg+xml"),
    "/sapin.svg": ("sapin.svg", "image/svg+xml"),
    "/evaluation.js": ("evaluation.js", "text/javascript"),
    "/evaluation.css": ("evaluation.css", "text/css"),
    "/consommation.js": ("consommation.js", "text/javascript"),
    "/consommation.css": ("consommation.css", "text/css"),
}
ENTETES = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; base-uri 'none'; "
                               "form-action 'none'; object-src 'none'; frame-ancestors 'none'",
}
ROUTES_LIMITEES = {
    "/api/traiter": 30,
    "/api/apercu": MAX_DOCUMENTS,
    "/api/lot": 60,
    "/api/page": 60,
    "/api/evaluation/bilan": 60,
}


def type_contenu(mime):
    return mime if mime == "image/png" else mime + "; charset=utf-8"


def numero_page(chemin, entetes):
    if chemin != "/api/page":
        return None
    numero = entetes.get("X-Page", "")
    if not re.fullmatch(r"[1-9][0-9]?", numero) or int(numero) > MAX_PAGES:
        raise ValueError("Numéro de page incorrect.")
    return int(numero)


def travailler(chemin, contenu, entetes, cle, *, numero, modele, poster):
    if chemin == "/api/lot":
        return ouvrir_lot(contenu), "application/json"
    if chemin == "/api/page":
        return rendre_page(contenu, numero), "image/png"
    if chemin not in ("/api/apercu", "/api/traiter"):
        raise ValueError("Traitement inconnu.")

    doc = Document.ouvrir(unquote(entetes.get("X-Fichier", "")), contenu)
    lecteur = entetes.get("X-Lecteur") == "1"
    pages = inventorier(contenu) if lecteur else []
    if chemin == "/api/apercu":
        if lecteur:
            resultat = {"texte": doc.texte, "qr": paiement_unique(pages, strict=False), "lecture": preparer(pages)}
        else:
            resultat = {"texte": doc.texte, "qr": lire_qr(doc.pdf)}
        return resultat, "application/json"

    mesure = Mesure(poster, Journal(), document=hashlib.sha256(contenu).hexdigest())
    resultat = traiter(doc, modele(cle.removeprefix("Bearer "), mesure), entetes.get("X-Type"),
                       lecteur=lecteur, pages=pages)
    if lecteur:
        resultat["lecture"] = preparer(pages, resultat)
    resultat["consommation"] = mesure.resume()
    return resultat, "application/json"


class Serveur(ThreadingHTTPServer):
    def __init__(self, port):
        super().__init__(("127.0.0.1", port), Requete)
        self.acces = threading.Lock()
        self.lectures = threading.BoundedSemaphore(2)
        self.requetes = {route: deque() for route in ROUTES_LIMITEES}

    def autoriser(self, route):
        with self.acces:
            maintenant = time.monotonic()
            demandes = self.requetes[route]
            while demandes and demandes[0] <= maintenant - 60:
                demandes.popleft()
            if len(demandes) >= ROUTES_LIMITEES[route]:
                return False
            demandes.append(maintenant)
            return True

    def handle_error(self, request, client_address):
        print("Connexion interrompue.", flush=True)


class Requete(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, *args):
        return

    def repondre(self, code, corps, mime="application/json"):
        if mime == "application/json":
            corps = json.dumps(corps, ensure_ascii=True).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", type_contenu(mime))
        self.send_header("Content-Length", str(len(corps)))
        for nom, valeur in ENTETES.items():
            self.send_header(nom, valeur)
        self.end_headers()
        self.wfile.write(corps)

    def erreur(self, code, message):
        self.repondre(code, {"erreur": message})

    def hote_local(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"localhost:{port}", f"127.0.0.1:{port}")

    def do_GET(self):
        if not self.hote_local():
            return self.erreur(403, "Accès local uniquement.")
        if self.path == "/api/evaluation":
            return self.repondre(200, plan_evaluation())
        if self.path == "/api/session":
            return self.repondre(200, {"cle": etat_coffre()})
        if self.path == "/api/consommation":
            return self.repondre(200, rapport_consommation())
        if self.path not in RESSOURCES:
            return self.erreur(404, "Page inconnue.")
        fichier, mime = RESSOURCES[self.path]
        try:
            contenu = (INTERFACE / fichier).read_bytes()
        except OSError:
            return self.erreur(404, "Fichier de l’interface introuvable.")
        self.repondre(200, contenu, mime)

    def do_POST(self):
        if not self.hote_local() or self.headers.get("Origin") != f"http://{self.headers['Host']}":
            return self.erreur(403, "Origine refusée.")
        if self.path == "/api/evaluation/bilan":
            return repondre_bilan(self)
        if self.path not in self.server.requetes:
            return self.erreur(404, "Traitement inconnu.")
        try:
            numero = numero_page(self.path, self.headers)
        except ValueError as erreur:
            return self.erreur(400, str(erreur))
        attendu = "application/zip" if self.path == "/api/lot" else "application/pdf"
        if self.headers.get_content_type() != attendu:
            return self.erreur(415, "Format de fichier inattendu.")
        if "Transfer-Encoding" in self.headers or len(self.headers.get_all("Content-Length", [])) != 1:
            return self.erreur(400, "Longueur du fichier requise.")
        taille = self.headers["Content-Length"]
        if not re.fullmatch(r"[0-9]{1,9}", taille) or not 0 < int(taille) <= MAX_OCTETS:
            return self.erreur(413, "Fichier vide ou trop volumineux. Limite de 8 Mo.")
        cle = self.headers.get("Authorization", "")
        if self.path == "/api/traiter" and not cle:
            # Pas de clé collée dans la page : on prend celle du coffre chiffré (coffre.py).
            try:
                cle = "Bearer " + (lire_cle() or "")
            except CoffreInvalide as erreur:
                return self.erreur(500, str(erreur))
        if self.path == "/api/traiter" and not re.fullmatch(r"Bearer [!-~]{8,512}", cle):
            return self.erreur(401, "Renseignez votre clé OpenAI.")
        nature = self.headers.get("X-Type")
        if nature not in (None, "facture", "offre", "autre"):
            return self.erreur(400, "Type de document inconnu.")
        if not self.server.autoriser(self.path) or not self.server.lectures.acquire(blocking=False):
            return self.erreur(429, "Trop de demandes. Réessayez dans une minute.")
        try:
            contenu = self.rfile.read(int(taille))
            if len(contenu) != int(taille):
                return self.erreur(400, "Transfert du PDF incomplet.")
            resultat, mime = travailler(self.path, contenu, self.headers, cle,
                                        numero=numero, modele=Modele, poster=envoyer)
        except PdfInvalide as erreur:
            return self.erreur(422, str(erreur))
        except ErreurModele as erreur:
            statut = erreur.statut if erreur.statut in (401, 403, 404, 422, 429) else 502
            return self.erreur(statut, str(erreur))
        except Exception:
            return self.erreur(500, "Lecture interrompue. Vérifiez cette pièce avant de réessayer.")
        finally:
            self.server.lectures.release()
        self.repondre(200, resultat, mime)


def creer_serveur(port=8000):
    return Serveur(port)


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description="Boîte de réception locale")
    arguments.add_argument("--port", default=8000, type=int)
    with creer_serveur(arguments.parse_args().port) as serveur:
        print(f"Ouvrez http://localhost:{serveur.server_port} · Ctrl+C pour arrêter", flush=True)
        try:
            serveur.serve_forever()
        except KeyboardInterrupt:
            pass

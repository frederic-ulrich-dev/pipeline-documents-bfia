"""Coffre de la clé OpenAI.

La clé est gardée chiffrée dans .env.chiffre (ignoré par git grâce à « .env* »).
La clé qui le déchiffre, la « clé maître », est rangée hors du projet :
~/.config/boite-reception/cle-maitre, lisible par vous seul.
Si le dossier du projet est copié, zippé ou commité par erreur, la clé OpenAI reste illisible.

    python coffre.py enregistrer   demande la clé (saisie masquée) et la chiffre
    python coffre.py etat          dit si une clé est enregistrée, sans jamais l'afficher
    python coffre.py supprimer     efface le coffre (la clé maître reste)

Docker : BFIA_COFFRE et BFIA_CLE_MAITRE indiquent où les fichiers sont montés.
"""
import argparse
import getpass
import os
import re
import sys
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


NOM = "OPENAI_API_KEY"
FORMAT = re.compile(r"[!-~]{8,512}")


class CoffreInvalide(Exception):
    pass


def chemin_coffre():
    return Path(os.environ.get("BFIA_COFFRE") or Path(__file__).parent / ".env.chiffre")


def chemin_maitre():
    defaut = Path.home() / ".config" / "boite-reception" / "cle-maitre"
    return Path(os.environ.get("BFIA_CLE_MAITRE") or defaut)


def ecrire_prive(chemin, contenu):
    """Écrit un fichier lisible par son seul propriétaire, d'un coup (jamais à moitié écrit)."""
    chemin.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    provisoire = chemin.with_name(chemin.name + ".tmp")
    descripteur = os.open(provisoire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descripteur, "wb") as fichier:
        fichier.write(contenu)
    os.replace(provisoire, chemin)


def lire_cle(coffre=None, maitre=None):
    """Renvoie la clé OpenAI déchiffrée, ou None si aucune clé n'est enregistrée."""
    coffre, maitre = Path(coffre or chemin_coffre()), Path(maitre or chemin_maitre())
    if not coffre.is_file():
        return None
    try:
        contenu = Fernet(maitre.read_bytes().strip()).decrypt(coffre.read_bytes().strip()).decode()
    except (OSError, ValueError, InvalidToken):
        raise CoffreInvalide("Le coffre de la clé ne s’ouvre pas : clé maître absente ou différente.") from None
    nom, _, cle = contenu.partition("=")
    if nom != NOM or not FORMAT.fullmatch(cle):
        raise CoffreInvalide("Le coffre de la clé est abîmé. Enregistrez la clé à nouveau.")
    return cle


def enregistrer(cle, coffre=None, maitre=None):
    if not FORMAT.fullmatch(cle):
        raise ValueError("Clé invalide : 8 à 512 caractères, sans espace.")
    coffre, maitre = Path(coffre or chemin_coffre()), Path(maitre or chemin_maitre())
    if not maitre.is_file():
        ecrire_prive(maitre, Fernet.generate_key())
    jeton = Fernet(maitre.read_bytes().strip()).encrypt(f"{NOM}={cle}".encode())
    ecrire_prive(coffre, jeton)


def etat(coffre=None, maitre=None):
    """« enregistree », « absente » ou « illisible ». Ne révèle jamais la clé."""
    try:
        return "enregistree" if lire_cle(coffre, maitre) else "absente"
    except CoffreInvalide:
        return "illisible"


def principal(arguments=None):
    lecteur = argparse.ArgumentParser(description="Coffre chiffré de la clé OpenAI")
    lecteur.add_argument("action", choices=("enregistrer", "etat", "supprimer"))
    action = lecteur.parse_args(arguments).action
    if action == "enregistrer":
        try:
            enregistrer(getpass.getpass("Collez la clé OpenAI (rien ne s’affiche), puis Entrée : ").strip())
        except ValueError as erreur:
            sys.exit(str(erreur))
        print(f"Clé chiffrée dans {chemin_coffre()}.\nClé maître : {chemin_maitre()} (à ne jamais partager).")
    elif action == "etat":
        print({"enregistree": "Clé enregistrée et lisible.", "absente": "Aucune clé enregistrée.",
               "illisible": "Coffre présent mais illisible : clé maître absente ou différente."}[etat()])
    else:
        chemin_coffre().unlink(missing_ok=True)
        print("Coffre supprimé.")


if __name__ == "__main__":
    principal()

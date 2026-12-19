from controle import controler, texte
from lecture import lire_qr
from reperage import paiement_unique


def objet_precis(objet):
    if not texte(objet):
        return False
    libelle = " ".join(objet.casefold().split()).rstrip(" .…:")
    return any(c.isalpha() for c in libelle) and libelle not in {
        "autre", "courrier", "document", "invitation", "n/a", "non précisé", "objet non précisé",
    }


def traiter(document, modele, type_confirme=None, *, lecteur=False, pages=None):
    confiance = None
    if type_confirme is not None:
        if type_confirme not in ("facture", "offre", "autre"):
            raise ValueError("Type de document inconnu.")
        nature = type_confirme
    elif document.texte.strip():
        nature, confiance = modele.trier(document.texte)
    else:
        nature = "incertain"

    donnees = {}
    if nature == "facture":
        if pages and not any(page["avertissement"] for page in pages):
            donnees["qr"] = paiement_unique(pages)
        else:
            donnees["qr"] = lire_qr(document.pdf)
    if lecteur and nature in ("facture", "offre", "autre"):
        donnees[nature] = modele.extraire(document, nature, lecteur=True)
    elif nature in ("facture", "offre"):
        donnees[nature] = modele.extraire(document, nature)

    statut, motif = controler(nature, donnees)
    if lecteur and nature == "autre" and not objet_precis(donnees[nature].get("objet")):
        statut, motif = "à vérifier", "Objet du document absent ou imprécis"
    if nature == "incertain" and not document.texte.strip():
        motif += " · Aucun texte exploitable dans le PDF"
    return {
        "fichier": document.nom, "type": nature, "donnees": donnees,
        "statut": statut, "motif": motif, "confiance": confiance,
        "manuel": type_confirme is not None,
    }

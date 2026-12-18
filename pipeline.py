from controle import controler
from lecture import lire_qr


def traiter(document, modele, type_confirme=None):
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
        donnees["qr"] = lire_qr(document.pdf)
    if nature in ("facture", "offre"):
        donnees[nature] = modele.extraire(document, nature)

    statut, motif = controler(nature, donnees)
    if nature == "incertain" and not document.texte.strip():
        motif += " · Aucun texte exploitable dans le PDF"
    return {
        "fichier": document.nom, "type": nature, "donnees": donnees,
        "statut": statut, "motif": motif, "confiance": confiance,
        "manuel": type_confirme is not None,
    }

import re
from datetime import date
from decimal import Decimal


TOLERANCE_ARRONDI = Decimal("0.02")


def texte(valeur):
    return isinstance(valeur, str) and bool(valeur.strip())


def date_valide(valeur):
    if not texte(valeur) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", valeur):
        return False
    try:
        date.fromisoformat(valeur)
        return True
    except ValueError:
        return False


def montant(valeur):
    if texte(valeur) and re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,2})?", valeur):
        return Decimal(valeur)
    return None


def verifier_facture(facture, qr):
    if not texte(facture.get("numero")):
        yield "Numéro de facture absent"
    sommes = {champ: montant(facture.get(champ)) for champ in ("ht", "tva", "ttc")}
    for champ, valeur in sommes.items():
        if valeur is None:
            yield f"Montant {champ.upper()} absent ou invalide"
    if None not in sommes.values():
        ecart = abs(sommes["ht"] + sommes["tva"] - sommes["ttc"])
        if ecart > TOLERANCE_ARRONDI:
            yield f"HT + TVA et TTC diffèrent de {ecart:.2f} CHF"
    if not qr:
        yield "QR-facture absent ou illisible"
        return
    if not texte(qr.get("iban")):
        yield "IBAN absent du QR"
    if not texte(qr.get("reference")):
        yield "Référence absente du QR"
    paiement, total = montant(qr.get("montant")), sommes["ttc"]
    if paiement is None:
        yield "Montant du QR absent ou invalide"
    elif qr.get("devise") != "CHF":
        yield "Devise du QR différente du CHF attendu"
    elif total is not None and paiement != total:
        yield f"Écart de {abs(paiement - total):.2f} CHF entre le QR et le TTC"


def verifier_offre(offre):
    if not texte(offre.get("validite")):
        yield "Validité de l’offre absente"
    lignes = offre.get("lignes")
    if not isinstance(lignes, list) or not lignes:
        yield "Aucune ligne d’offre"
        return
    for i, ligne in enumerate(lignes, 1):
        quantite = ligne.get("quantite") if isinstance(ligne, dict) else None
        if not (texte(quantite) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", quantite)
                and Decimal(quantite) > 0 and texte(ligne.get("designation"))
                and montant(ligne.get("prix")) is not None):
            yield f"Ligne {i} incomplète ou invalide"


def controler(nature, donnees):
    if nature == "autre":
        return "ok", ""
    if nature not in ("facture", "offre"):
        return "à vérifier", "À trier à la main"
    piece = donnees.get(nature) or {}
    motifs = []
    if not texte(piece.get("fournisseur")):
        motifs.append("Fournisseur absent")
    if not date_valide(piece.get("date")):
        motifs.append("Date absente ou invalide")
    if nature == "facture":
        motifs.extend(verifier_facture(piece, donnees.get("qr")))
    else:
        motifs.extend(verifier_offre(piece))
    return ("à vérifier", " · ".join(motifs)) if motifs else ("ok", "")

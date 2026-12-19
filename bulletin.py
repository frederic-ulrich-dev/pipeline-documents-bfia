import re

from controle import montant, texte


TITRES = {
    "récépissé": ("Récépissé", "Partie à conserver comme justificatif après un paiement au guichet."),
    "empfangsschein": ("Récépissé", "Partie réservée à la quittance de paiement."),
    "section paiement": ("Section paiement", "Données de règlement à rapprocher du corps de la facture."),
    "zahlteil": ("Section paiement", "Données de règlement à rapprocher du corps de la facture."),
    "point de dépôt": ("Point de dépôt", "Emplacement prévu pour le guichet."),
    "annahmestelle": ("Point de dépôt", "Emplacement prévu pour le guichet."),
}
RUBRIQUES = {
    "compte / payable à": ("Bénéficiaire", "Compte et coordonnées du bénéficiaire du paiement."),
    "référence": ("Référence", "La référence permet au bénéficiaire de rapprocher le versement de la facture."),
    "payable par": ("Payeur", "Le payeur du bulletin peut différer du destinataire de facturation."),
    "informations supplémentaires": ("Informations complémentaires", "Mention communiquée avec le règlement."),
    "monnaie montant": ("Montant du bulletin", "Le montant imprimé sur le bulletin est distinct du total facturé."),
}
for allemand, francais in (("konto / zahlbar an", "compte / payable à"), ("referenz", "référence"),
                            ("zahlbar durch", "payable par"), ("zusätzliche informationen", "informations supplémentaires"),
                            ("währung betrag", "monnaie montant")):
    RUBRIQUES[allemand] = RUBRIQUES[francais]


def separer(zones):
    corps = []
    rubriques = {}
    page = None
    for z in zones:
        if z["type"] == "qr":
            continue
        texte_zone = z["texte"].casefold().strip()
        if texte_zone in ("récépissé", "empfangsschein", "section paiement", "zahlteil"):
            page = z["page"]
        if z["page"] != page:
            corps.append(z)
            continue
        colonne = int(z["rect"][0] >= .27) + int(z["rect"][0] >= .55)
        if texte_zone in RUBRIQUES:
            rubriques[colonne] = RUBRIQUES[texte_zone]
        mention = TITRES.get(texte_zone, rubriques.get(colonne))
        if mention:
            titre, detail = mention
            z.update(champ="bulletin", titre=titre, detail=detail, etat="description")
            if titre in ("Référence", "Bénéficiaire") and re.search(r"\d(?:\s*\d){5}", texte_zone):
                z["texte"] = "Coordonnées du bulletin"
    return corps


def comparer(z, qr, total, divergents):
    valeur = montant(qr.get("montant"))
    devise = qr.get("devise") or ""
    ttc = montant(total.get("nombre")) if total else None
    z.update(champ="qr", titre="Montant du QR", source="QR décodé localement",
             valeur=f"{valeur:.2f} {devise}" if valeur is not None else "Montant absent",
             etat="anomalie", action="Vérifier le bulletin avant tout règlement.")
    if divergents:
        detail = "Plusieurs QR-factures différents sur le même document."
    elif valeur is None:
        detail = "QR lisible, montant absent. Impossible de le comparer au total imprimé."
    elif devise != "CHF":
        detail = "Devise du QR différente du CHF attendu."
    elif ttc is None:
        z["etat"] = "incertain"
        detail = "Total à payer absent ou ambigu. Emplacement à confirmer."
    else:
        z["liens"] = [total["id"]]
        total.setdefault("liens", []).append(z["id"])
        ecart = abs(ttc - valeur)
        if ecart:
            detail = f"Écart de {ecart:.2f} CHF entre le QR et le TTC"
            total["etat"] = "anomalie"
            total["action"] = z["action"] = "Faire confirmer le montant par le fournisseur avant paiement."
        else:
            detail = "Le montant du QR correspond au total imprimé au centime près."
            z.update(etat="controle", action="")
        precision = f"{detail} · QR {valeur:.2f} CHF · TTC {ttc:.2f} CHF."
        total["detail"] = precision + " " + total["detail"]
        z["detail"] = precision
    z.setdefault("detail", detail)
    if not texte(qr.get("reference")) or not texte(qr.get("iban")):
        z.update(etat="anomalie", action="Faire compléter les coordonnées du règlement.")
        detail += " · IBAN ou référence du QR à vérifier"
        z["detail"] += " IBAN ou référence du QR à vérifier."
    return detail if z["etat"] != "controle" else ""


def rapprocher(zones, nature):
    totaux = [z for z in zones if z.get("champ") == "ttc"]
    total = totaux[0] if len(totaux) == 1 else None
    codes = [(z, z.pop("paiement", None)) for z in zones if z["type"] == "qr"]
    paiements = [qr for _, qr in codes if qr]
    divergents = any(qr != paiements[0] for qr in paiements)
    alertes = []
    for z, qr in codes:
        if not qr or nature != "facture":
            z.update(etat="incertain", titre="Code QR", detail="Ce code ne permet pas de valider une facture.")
            continue
        probleme = comparer(z, qr, total, divergents)
        if probleme:
            alertes.append(probleme)
    if nature == "facture" and not paiements:
        alertes.append("QR-facture absent ou illisible")
    return alertes

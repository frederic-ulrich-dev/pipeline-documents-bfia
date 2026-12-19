ETATS = ("controle", "description", "anomalie", "incertain", "inconnu")


def mesurer(pages):
    effectifs = dict.fromkeys(ETATS, 0)
    complet = True
    for page in pages:
        if page.get("avertissement") or not page["zones"]:
            complet = False
        for zone in page["zones"]:
            effectifs[zone.get("etat", "inconnu")] += 1
    total = sum(effectifs.values())
    analysees = total - effectifs["incertain"] - effectifs["inconnu"]
    return {
        "etats": effectifs, "total": total, "analysees": analysees,
        "pourcentage": analysees * 100 // total if complet and total else None,
    }

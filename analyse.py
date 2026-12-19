import re
import unicodedata
from collections import defaultdict
from decimal import Decimal

from bulletin import rapprocher, separer
from controle import montant
from couverture import mesurer
from destinataire import verifier_destinataire
from lecture_lignes import expliquer


TYPES = {"facture": "facture", "rechnung": "facture", "offre": "offre",
         "angebot": "offre", "devis": "offre", "offerte": "offre", "invitation": "autre"}
IDENTIFIANT = re.compile(r"\b(?:CH|LI|RF)\s*\d{2}(?:[ \-]?[0-9A-Z]){10,21}\b|"
                         r"(?<!\d)(?:\d[ \-]?){16,}", re.I)


def normaliser(texte):
    return " ".join(unicodedata.normalize("NFKC", texte).casefold().replace("’", "'").split())


def identifier(zones):
    indices = {TYPES[normaliser(z["texte"])] for z in zones if normaliser(z["texte"]) in TYPES}
    return indices.pop() if len(indices) == 1 else "incertain"


def situer_parties(zones, nature, piece):
    resultat = verifier_destinataire(zones, piece.get("destinataire"))
    for z in zones:
        if z["id"] in resultat["ids"]:
            z.update(champ="destinataire", titre=resultat["titre"], valeur=resultat["valeur"],
                     etat=resultat["etat"], detail=resultat["detail"], action=resultat["action"],
                     attendu=resultat["attendu"], source="Bloc destinataire et coordonnées de référence")
        elif normaliser(z["texte"]) in TYPES:
            z.update(champ="nature", titre="Nature du document", etat="description",
                     detail="Intitulé imprimé en tête de la pièce.")
    if len(zones) >= 2:
        premier, suivant = zones[:2]
        en_tete = premier["rect"][1] < .25 and suivant["rect"][1] < .3
        adresse = re.search(r"\b\d{4,5}\s+\D", suivant["texte"])
        if (en_tete and adresse and "champ" not in premier and "champ" not in suivant
                and premier["rect"][0] < .32 and premier["page"] == suivant["page"]):
            premier.update(champ="emetteur", titre="Émetteur", etat="description",
                           detail="Nom figurant au-dessus de l’adresse d’en-tête.")
            suivant.update(champ="adresse", titre="Adresse d’en-tête", etat="description",
                           detail="Adresse figurant sous le nom de l’émetteur.")
    if nature == "facture" or resultat["ids"]:
        return resultat


def annoter(zones, annotations):
    pages = {}
    for z in zones:
        pages.setdefault(z["page"], []).append((z, normaliser(z["texte"])))
    non_liees = 0
    limite = min(len(annotations), 500)
    for note in annotations[:limite]:
        extrait = normaliser(note["extrait"])
        if len(extrait) < 5 or not any(c.isalpha() for c in extrait):
            non_liees += 1
            continue
        motif = re.compile(r"(?<!\w)" + re.escape(extrait) + r"(?!\w)")
        resultats = [z for z, texte in pages.get(note["page"], [])
                     for _ in motif.finditer(texte)]
        if len(resultats) != 1:
            non_liees += 1
            for z in resultats:
                if "etat" not in z:
                    z.update(etat="incertain", titre="Emplacement à confirmer",
                             detail="Plusieurs passages correspondent au même extrait.")
            continue
        z = resultats[0]
        if not z.get("etat") or z["etat"] == "inconnu":
            z.update(etat="description", titre=note["titre"], detail=note["explication"],
                     source="Extraction du modèle")
        elif z["etat"] == "description":
            z["explication"] = note["explication"]
    return non_liees + len(annotations) - limite


def comparer_lignes(zones, piece):
    if "lignes" not in piece:
        return
    papier, extraction = defaultdict(list), defaultdict(list)
    for z in zones:
        if "article" in z:
            papier[normaliser(z["article"]["designation"])].append(z)
    for ligne in piece["lignes"]:
        extraction[normaliser(ligne.get("designation") or "")].append(ligne)
    for nom, candidats in papier.items():
        if len(candidats) != 1 or len(extraction[nom]) != 1:
            for z in candidats:
                if z.get("etat") != "anomalie":
                    z.update(etat="incertain", action="Identifier la ligne correspondante dans l’extraction.")
            yield "Rapprochement des lignes à confirmer"
            continue
        z, extrait = candidats[0], extraction[nom][0]
        ligne = z["article"]
        champs = []
        for champ, libelle in (("quantite", "quantité"), ("prix", "prix unitaire")):
            brut = extrait.get(champ) or ""
            if not re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,6})?", brut) or Decimal(brut) != Decimal(ligne[champ]):
                champs.append(libelle)
        if champs:
            message = "Désaccord avec l’extraction pour " + ligne["designation"] + " (" + ", ".join(champs) + ")"
            z.update(etat="anomalie", action=message + ". Vérifier la ligne sur l’original.")
            yield message
    if extraction.keys() - papier.keys():
        yield "Une ou plusieurs lignes extraites restent à localiser"


def masquer_identifiants(zone):
    zone.pop("article", None)
    for nom in ("texte", "valeur", "titre", "detail", "action", "explication"):
        if zone.get(nom):
            zone[nom] = IDENTIFIANT.sub("•••", zone[nom])


def verifier_montants(zones, piece):
    for champ in ("ht", "tva", "ttc"):
        valeur = montant(piece.get(champ))
        candidats = [z for z in zones if z.get("champ") == champ]
        if valeur is None or len(candidats) != 1:
            continue
        zone = candidats[0]
        lu = montant(zone.get("nombre"))
        if lu is not None and valeur != lu:
            motif = f"{champ.upper()} différent entre l’extraction et le texte imprimé"
            zone.update(etat="anomalie", action="Comparer les montants avec l’original.")
            zone["detail"] += f" {motif} ({valeur:.2f} et {lu:.2f} CHF)."
            yield motif


def preparer(pages, fiche=None):
    zones = []
    for page in pages:
        for z in page["zones"]:
            z["page"] = page["numero"]
            zones.append(z)
    corps = separer(zones)
    nature = fiche["type"] if fiche else identifier(corps)
    piece = fiche["donnees"].get(nature, {}) if fiche else {}
    destinataire = situer_parties(corps, nature, piece)
    alertes = expliquer(corps, nature)
    alertes.extend(rapprocher(zones, nature))
    alertes.extend(verifier_montants(corps, piece))
    alertes.extend(comparer_lignes(corps, piece))
    if nature == "facture" and destinataire["etat"] != "controle":
        alertes.append(destinataire["titre"] + " · " + destinataire["detail"])
    notes = piece.pop("annotations", [])
    non_liees = annoter(corps, notes)
    if fiche and nature == "autre" and non_liees == len(notes):
        alertes.append("Contenu du courrier à confirmer sur l’original")
    for z in zones:
        z.setdefault("etat", "inconnu")
        z.setdefault("titre", "Passage non analysé")
        z.setdefault("source", "Texte du PDF")
        z.setdefault("valeur", z["texte"])
        z.setdefault("detail", "Ce passage est lisible, mais son rôle reste à examiner.")
        masquer_identifiants(z)
    couverture = mesurer(pages)
    if couverture["pourcentage"] is None:
        alertes.append("Inventaire incomplet · consulter les pages signalées")
    if fiche:
        if fiche["motif"]:
            alertes = fiche["motif"].split(" · ") + alertes
        alertes = [IDENTIFIANT.sub("•••", texte) for texte in alertes]
        if alertes:
            fiche.update(statut="à vérifier", motif=" · ".join(dict.fromkeys(alertes)))
    return {"pages": pages, "nature": nature, "destinataire": destinataire,
            "alertes": list(dict.fromkeys(alertes)), "couverture": couverture,
            "non_liees": non_liees, "modele": bool(piece)}

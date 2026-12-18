"""Bonus 1 · Justesse et stabilité des lectures (issue #3).

Ce fichier ne contacte aucun modèle. Les lectures sont faites par la page, avec le même
chemin que le bouton « Traiter » (/api/traiter). Ici, on compare seulement des fiches
déjà produites :

- justesse : chaque champ lu est comparé à la réponse relevée à la main ;
- stabilité : dix lectures du même PDF sont comparées entre elles, champ par champ.
"""

import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from modele import MODELE


REFERENCES = Path(__file__).parent / "references" / "references.json"
A_REMPLIR = "À REMPLIR"
LECTURES_STABILITE = 10
TAILLE_BILAN = 512 * 1024

# Comment comparer chaque champ. Un montant se compare en décimal, un texte sans tenir
# compte des majuscules, des espaces en trop ni de la forme des apostrophes.
GENRES = {
    "type": "texte", "statut": "texte",
    "fournisseur": "texte", "numero": "texte", "validite": "texte", "designation": "texte",
    "date": "date",
    "ht": "montant", "tva": "montant", "ttc": "montant", "prix": "montant", "montant": "montant",
    "quantite": "nombre",
}
CHAMPS = {
    "facture": ("fournisseur", "date", "numero", "ht", "tva", "ttc"),
    "offre": ("fournisseur", "date", "validite"),
}
CHAMPS_LIGNE = ("designation", "quantite", "prix")


class ReferenceInvalide(ValueError):
    pass


# ---------------------------------------------------------------- Normalisation

def nombre(valeur):
    """Décimal pour "2954.35", "2954.350" ou "-400.00". None si ce n'est pas un nombre simple."""
    if isinstance(valeur, str) and re.fullmatch(r"\s*-?[0-9]{1,12}(?:\.[0-9]{1,6})?\s*", valeur):
        try:
            return Decimal(valeur.strip())
        except InvalidOperation:
            return None
    return None


def normaliser(valeur, genre="texte"):
    """Forme comparable d'une valeur. None reste None : un champ absent n'est pas un texte vide."""
    if valeur is None:
        return None
    if not isinstance(valeur, str):
        return ("invalide", repr(valeur)[:200])
    if genre in ("montant", "nombre") and (decimal := nombre(valeur)) is not None:
        return ("nombre", decimal.normalize())
    texte = unicodedata.normalize("NFKC", valeur)
    texte = texte.replace("’", "'").replace("‘", "'").replace("`", "'")
    texte = " ".join(texte.split()).casefold()
    return ("texte", texte) if texte else None


def acceptees(attendu):
    """Une référence peut donner une valeur ou une liste de réponses acceptées."""
    return attendu if isinstance(attendu, list) else [attendu]


def juste(attendu, obtenu, genre):
    forme = normaliser(obtenu, genre)
    return any(normaliser(valeur, genre) == forme for valeur in acceptees(attendu))


# ---------------------------------------------------------------- Références

def empreinte(contenu):
    return hashlib.sha256(contenu).hexdigest()


def a_remplir(reference, chemin=""):
    """Liste des emplacements encore marqués « À REMPLIR »."""
    if isinstance(reference, dict):
        return [p for cle, valeur in reference.items() for p in a_remplir(valeur, f"{chemin}.{cle}".strip("."))]
    if isinstance(reference, list):
        return [p for i, valeur in enumerate(reference, 1) for p in a_remplir(valeur, f"{chemin}[{i}]")]
    return [chemin] if reference == A_REMPLIR else []


def verifier_valeur(valeur, genre, chemin):
    for choix in acceptees(valeur):
        if choix is None or choix == A_REMPLIR:
            continue
        if not isinstance(choix, str) or not choix.strip():
            raise ReferenceInvalide(f"{chemin} : texte, liste de textes ou null attendu.")
        if genre in ("montant", "nombre") and nombre(choix) is None:
            raise ReferenceInvalide(f"{chemin} : nombre décimal attendu, par exemple \"2954.35\".")
        if genre == "date" and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", choix):
            raise ReferenceInvalide(f"{chemin} : date au format AAAA-MM-JJ attendue.")
    if isinstance(valeur, list) and not valeur:
        raise ReferenceInvalide(f"{chemin} : liste vide.")


def verifier_references(references):
    """Contrôle la forme du fichier. Les « À REMPLIR » sont permis ici, refusés par pret()."""
    if not isinstance(references, dict) or not isinstance(references.get("documents"), dict):
        raise ReferenceInvalide("Le fichier doit contenir un objet « documents ».")
    documents = references["documents"]
    if not documents:
        raise ReferenceInvalide("Aucun document de référence.")
    if references.get("stabilite") not in documents:
        raise ReferenceInvalide("« stabilite » doit nommer un des documents de référence.")
    for nom, ref in documents.items():
        if not isinstance(ref, dict) or not nom.lower().endswith(".pdf"):
            raise ReferenceInvalide(f"{nom} : document de référence invalide.")
        if not re.fullmatch(r"[0-9a-f]{64}", str(ref.get("empreinte", ""))):
            raise ReferenceInvalide(f"{nom} : empreinte SHA-256 manquante.")
        nature = ref.get("type")
        if nature not in ("facture", "offre", "autre"):
            raise ReferenceInvalide(f"{nom} : type facture, offre ou autre attendu.")
        verifier_valeur(ref.get("statut"), "texte", f"{nom}.statut")
        if nature == "facture":
            verifier_valeur((ref.get("qr") or {}).get("montant"), "montant", f"{nom}.qr.montant")
        if nature in CHAMPS:
            piece = ref.get(nature)
            if not isinstance(piece, dict):
                raise ReferenceInvalide(f"{nom} : section « {nature} » manquante.")
            for champ in CHAMPS[nature]:
                if champ not in piece:
                    raise ReferenceInvalide(f"{nom}.{nature}.{champ} : champ manquant.")
                verifier_valeur(piece[champ], GENRES[champ], f"{nom}.{nature}.{champ}")
        if nature == "offre":
            lignes = ref["offre"].get("lignes")
            if not isinstance(lignes, list) or not all(isinstance(l, dict) for l in lignes):
                raise ReferenceInvalide(f"{nom}.offre.lignes : liste de lignes attendue.")
            for i, ligne in enumerate(lignes, 1):
                for champ in CHAMPS_LIGNE:
                    verifier_valeur(ligne.get(champ), GENRES[champ], f"{nom}.offre.lignes[{i}].{champ}")
    return references


def charger_references(chemin=None):
    chemin = chemin or REFERENCES
    try:
        references = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, ValueError) as erreur:
        raise ReferenceInvalide(f"Fichier de références illisible ({Path(chemin).name}).") from erreur
    return verifier_references(references)


def appels_prevus(nature):
    """Tri, plus extraction pour une facture ou une offre."""
    return 2 if nature in ("facture", "offre") else 1


def plan(chemin=None):
    """Ce que la page doit savoir avant de lancer : documents, empreintes, coût, références prêtes."""
    try:
        references = charger_references(chemin)
    except ReferenceInvalide as erreur:
        return {"pret": False, "erreur": str(erreur), "modele": MODELE}
    documents = references["documents"]
    manquants = a_remplir(documents)
    stable = references["stabilite"]
    return {
        "pret": not manquants,
        "erreur": (f"Références à compléter : {len(manquants)} valeur(s) « {A_REMPLIR} » "
                   f"dans references/references.json.") if manquants else "",
        "manquants": manquants[:20],
        "modele": MODELE,
        "documents": [{"fichier": nom, "empreinte": ref["empreinte"]} for nom, ref in documents.items()],
        "stabilite": {"fichier": stable, "lectures": LECTURES_STABILITE},
        "appels": (sum(appels_prevus(ref["type"]) for ref in documents.values())
                   + LECTURES_STABILITE * appels_prevus(documents[stable]["type"])),
    }


# ---------------------------------------------------------------- Lecture des fiches

def champ_texte(valeur):
    return valeur if isinstance(valeur, str) or valeur is None else None


def aplatir(fiche):
    """Fiche → {"type": …, "facture.ttc": …, "offre.lignes[1].prix": …}. Une erreur donne un seul champ."""
    if not isinstance(fiche, dict):
        return {"erreur": "Fiche illisible"}
    if fiche.get("erreur") is not None:
        return {"erreur": str(fiche.get("erreur"))[:300]}
    valeurs = {"type": champ_texte(fiche.get("type")), "statut": champ_texte(fiche.get("statut"))}
    donnees = fiche.get("donnees") if isinstance(fiche.get("donnees"), dict) else {}
    qr = donnees.get("qr")
    if isinstance(qr, dict):
        valeurs["qr.montant"] = champ_texte(qr.get("montant"))
    for nature, champs in CHAMPS.items():
        piece = donnees.get(nature)
        if not isinstance(piece, dict):
            continue
        for champ in champs:
            valeurs[f"{nature}.{champ}"] = champ_texte(piece.get(champ))
        if nature == "offre":
            lignes = piece.get("lignes") if isinstance(piece.get("lignes"), list) else []
            for i, ligne in enumerate(lignes, 1):
                ligne = ligne if isinstance(ligne, dict) else {}
                for champ in CHAMPS_LIGNE:
                    valeurs[f"offre.lignes[{i}].{champ}"] = champ_texte(ligne.get(champ))
    return valeurs


def genre_de(chemin):
    return GENRES.get(chemin.rsplit(".", 1)[-1], "texte")


def famille(chemin):
    """Regroupe les scores : toutes les lignes d'offre dans « offre.lignes.prix », et le fournisseur
    ou la date d'une facture et d'une offre dans un même champ."""
    chemin = re.sub(r"\[[0-9]+\]", "", chemin)
    return chemin.split(".", 1)[1] if chemin in ("facture.fournisseur", "facture.date",
                                                  "offre.fournisseur", "offre.date") else chemin


# ---------------------------------------------------------------- Justesse

def attendus(reference):
    """Référence → {"type": …, "facture.ttc": …} avec la même forme que aplatir()."""
    valeurs = {"type": reference["type"], "statut": reference.get("statut")}
    nature = reference["type"]
    if nature == "facture":
        valeurs["qr.montant"] = (reference.get("qr") or {}).get("montant")
    if nature in CHAMPS:
        for champ in CHAMPS[nature]:
            valeurs[f"{nature}.{champ}"] = reference[nature][champ]
    if nature == "offre":
        for i, ligne in enumerate(reference["offre"]["lignes"], 1):
            for champ in CHAMPS_LIGNE:
                valeurs[f"offre.lignes[{i}].{champ}"] = ligne.get(champ)
    return valeurs


def comparer(reference, fiche):
    """Une ligne par champ attendu : attendu, obtenu, juste."""
    obtenus = aplatir(fiche)
    lignes = []
    for chemin, attendu in attendus(reference).items():
        obtenu = obtenus.get(chemin)
        lignes.append({"champ": chemin, "attendu": attendu, "obtenu": obtenu,
                       "juste": "erreur" not in obtenus and juste(attendu, obtenu, genre_de(chemin))})
    if reference["type"] == "offre":
        prevues = len(reference["offre"]["lignes"])
        lues = len({c.split("]")[0] for c in obtenus if c.startswith("offre.lignes[")})
        lignes.append({"champ": "offre.nombre_lignes", "attendu": str(prevues),
                       "obtenu": str(lues) if "erreur" not in obtenus else None, "juste": lues == prevues})
    return {"erreur": obtenus.get("erreur"), "champs": lignes}


def bilan_justesse(references, fiches):
    documents = []
    scores = {}
    for nom, reference in references["documents"].items():
        resultat = comparer(reference, fiches.get(nom))
        documents.append({"fichier": nom, **resultat})
        for ligne in resultat["champs"]:
            score = scores.setdefault(famille(ligne["champ"]), {"justes": 0, "total": 0})
            score["total"] += 1
            score["justes"] += ligne["juste"]
    justes = sum(s["justes"] for s in scores.values())
    total = sum(s["total"] for s in scores.values())
    return {
        "documents": documents,
        "champs": [{"champ": champ, **score} for champ, score in scores.items()],
        "justes": justes, "total": total,
    }


# ---------------------------------------------------------------- Stabilité

def bilan_stabilite(fichier, fiches):
    """Compte, pour chaque champ, combien de lectures donnent la réponse la plus fréquente."""
    lectures = [aplatir(fiche) for fiche in fiches]
    total = len(lectures)
    chemins = list(dict.fromkeys(chemin for lecture in lectures for chemin in lecture))
    champs = []
    for chemin in chemins:
        formes = Counter()
        exemples = {}
        for lecture in lectures:
            valeur = lecture.get(chemin)
            forme = normaliser(valeur, genre_de(chemin)) if chemin != "erreur" else valeur
            formes[forme] += 1
            exemples.setdefault(forme, valeur)
        variantes = [{"valeur": exemples[forme], "nombre": n} for forme, n in formes.most_common()]
        champs.append({"champ": chemin, "identiques": variantes[0]["nombre"], "variantes": variantes})
    signatures = Counter(
        tuple(sorted((c, repr(normaliser(v, genre_de(c)) if c != "erreur" else v)) for c, v in lecture.items()))
        for lecture in lectures
    )
    confiances = [f.get("confiance") for f in fiches
                  if isinstance(f, dict) and type(f.get("confiance")) in (int, float)]
    return {
        "fichier": fichier,
        "lectures": total,
        "identiques": signatures.most_common(1)[0][1] if signatures else 0,
        "champs": champs,
        "variables": [c["champ"] for c in champs if c["identiques"] < total],
        "confiance": {"min": round(min(confiances), 4), "max": round(max(confiances), 4)} if confiances else None,
    }


# ---------------------------------------------------------------- Bilan complet

def verifier_lot(corps, references):
    if not isinstance(corps, dict) or set(corps) != {"justesse", "stabilite"}:
        raise ReferenceInvalide("Bilan attendu : « justesse » et « stabilite ».")
    justesse, stabilite = corps["justesse"], corps["stabilite"]
    if not isinstance(justesse, dict) or set(justesse) != set(references["documents"]):
        raise ReferenceInvalide("Il faut une lecture pour chacun des documents de référence.")
    if not isinstance(stabilite, list) or len(stabilite) != LECTURES_STABILITE:
        raise ReferenceInvalide(f"Il faut exactement {LECTURES_STABILITE} lectures de stabilité.")
    if not all(isinstance(f, dict) for f in [*justesse.values(), *stabilite]):
        raise ReferenceInvalide("Chaque lecture doit être une fiche ou une erreur.")


def bilan(corps, chemin=None):
    references = charger_references(chemin)
    manquants = a_remplir(references["documents"])
    if manquants:
        raise ReferenceInvalide(f"Références à compléter : {len(manquants)} valeur(s) « {A_REMPLIR} ».")
    verifier_lot(corps, references)
    return {
        "modele": MODELE,
        "justesse": bilan_justesse(references, corps["justesse"]),
        "stabilite": bilan_stabilite(references["stabilite"], corps["stabilite"]),
    }


def repondre_bilan(requete):
    """Route POST /api/evaluation/bilan, appelée par app.py après le contrôle d'origine.

    Aucun appel au modèle et aucune clé : la page envoie les fiches déjà lues.
    """
    if requete.headers.get_content_type() != "application/json":
        return requete.erreur(415, "Bilan attendu au format JSON.")
    taille = requete.headers.get("Content-Length", "")
    if ("Transfer-Encoding" in requete.headers or not re.fullmatch(r"[0-9]{1,9}", taille)
            or not 0 < int(taille) <= TAILLE_BILAN):
        return requete.erreur(413, "Bilan vide ou trop volumineux.")
    if not requete.server.autoriser(requete.path):
        return requete.erreur(429, "Trop de demandes. Réessayez dans une minute.")
    contenu = requete.rfile.read(int(taille))
    try:
        corps = json.loads(contenu)
    except (ValueError, RecursionError):
        return requete.erreur(400, "Bilan illisible.")
    try:
        resultat = bilan(corps)
    except ReferenceInvalide as erreur:
        return requete.erreur(422, str(erreur))
    except Exception:
        return requete.erreur(500, "Calcul du bilan interrompu.")
    requete.repondre(200, resultat)


if __name__ == "__main__":
    # Aide pour changer de document de référence :
    #   .venv/bin/python evaluation.py --empreinte essais/lot/03-rechnung-kaffee.pdf
    if len(sys.argv) >= 3 and sys.argv[1] == "--empreinte":
        for fichier in sys.argv[2:]:
            print(empreinte(Path(fichier).read_bytes()), Path(fichier).name)
    else:
        print(json.dumps(plan(), ensure_ascii=False, indent=2))

"""Note un passage du banc d'essai à partir d'attendu.json et des résultats JSONL.

    python essais/rapport.py
    python essais/rapport.py --prix-entree X --prix-sortie Y   (prix par million de jetons)

Aucun appel réseau. Écrit essais/sortie/rapport.md et affiche un résumé.
"""

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ICI = Path(__file__).resolve().parent
if str(ICI.parent) not in sys.path:
    sys.path.insert(0, str(ICI.parent))

from evaluation import CHAMPS, CHAMPS_LIGNE, famille, genre_de, juste  # noqa: E402

NATURES = ("facture", "offre", "autre", "incertain")
OBTENUS = NATURES + ("erreur",)
CHAMPS_QR = ("iban", "montant", "devise", "reference")


# ---------------------------------------------------------------- Lecture

def charger_attendu(lot):
    return json.loads((Path(lot) / "attendu.json").read_text(encoding="utf-8"))


def charger_resultats(chemin):
    """Dernière ligne par fichier : une reprise remplace une erreur précédente."""
    lignes = {}
    chemin = Path(chemin)
    if not chemin.exists():
        return lignes
    for texte in chemin.read_text(encoding="utf-8").splitlines():
        try:
            ligne = json.loads(texte)
        except ValueError:
            continue
        if isinstance(ligne, dict) and isinstance(ligne.get("fichier"), str):
            lignes[ligne["fichier"]] = ligne
    return lignes


# ---------------------------------------------------------------- Comparaison

def comparer_champ(chemin, attendu, obtenu):
    return {"champ": chemin, "famille": famille(chemin), "attendu": attendu, "obtenu": obtenu,
            "juste": juste(attendu, obtenu, genre_de(chemin))}


def comparer_piece(nature, reference, piece):
    piece = piece if isinstance(piece, dict) else {}
    lignes = [comparer_champ(f"{nature}.{champ}", reference[champ], piece.get(champ)) for champ in CHAMPS[nature]]
    if nature == "offre":
        lues = piece.get("lignes") if isinstance(piece.get("lignes"), list) else []
        for i, ligne in enumerate(reference["lignes"]):
            obtenue = lues[i] if i < len(lues) and isinstance(lues[i], dict) else {}
            lignes += [comparer_champ(f"offre.lignes[{i + 1}].{champ}", ligne[champ], obtenue.get(champ))
                       for champ in CHAMPS_LIGNE]
        prevues = str(len(reference["lignes"]))
        lignes.append({"champ": "offre.nombre_lignes", "famille": "offre.nombre_lignes", "attendu": prevues,
                       "obtenu": str(len(lues)), "juste": str(len(lues)) == prevues})
    return lignes


def comparer_document(attendu, ligne):
    fiche = (ligne or {}).get("fiche")
    obtenu = fiche.get("type") if isinstance(fiche, dict) else "erreur"
    resultat = {"fichier": attendu["fichier"], "attendu": attendu, "type_attendu": attendu["types"][0],
                "type_obtenu": obtenu if obtenu in NATURES else "erreur", "tri_juste": obtenu in attendu["types"],
                "champs": [], "qr": None, "statut": None, "erreur": (ligne or {}).get("erreur")}
    if obtenu not in NATURES:
        return resultat
    donnees = fiche.get("donnees") if isinstance(fiche.get("donnees"), dict) else {}
    statut = attendu["statuts"][obtenu if resultat["tri_juste"] else attendu["types"][0]]
    resultat["statut"] = {"attendu": statut, "obtenu": fiche.get("statut"),
                          "juste": resultat["tri_juste"] and fiche.get("statut") == statut}
    if obtenu == "facture":
        lu = donnees.get("qr")
        resultat["qr"] = {"attendu": attendu["qr"], "obtenu": lu, "juste": lu == attendu["qr"]}
    if resultat["tri_juste"] and obtenu in attendu["champs"]:
        resultat["champs"] = comparer_piece(obtenu, attendu["champs"][obtenu], donnees.get(obtenu))
    return resultat


# ---------------------------------------------------------------- Agrégats

def score(justes, total):
    return {"justes": justes, "total": total}


def pourcent(s):
    return f"{100 * s['justes'] / s['total']:.1f} %" if s["total"] else "–"


def groupes(document):
    a = document["attendu"]
    return ([("catégorie", a["categorie"]), ("langue", a["langue"]), ("gabarit", a["gabarit"])]
            + [("étiquette", tag) for tag in a["tags"]])


def agreger(documents):
    par_groupe = defaultdict(lambda: {"tri": [0, 0], "champs": [0, 0], "statut": [0, 0]})
    par_champ = defaultdict(lambda: [0, 0])
    for doc in documents:
        for groupe in groupes(doc) + [("type", doc["type_attendu"])]:
            cible = par_groupe[groupe]
            cible["tri"][0] += doc["tri_juste"]
            cible["tri"][1] += 1
            for champ in doc["champs"]:
                cible["champs"][0] += champ["juste"]
                cible["champs"][1] += 1
            if doc["statut"]:
                cible["statut"][0] += doc["statut"]["juste"]
                cible["statut"][1] += 1
        for champ in doc["champs"]:
            par_champ[champ["famille"]][0] += champ["juste"]
            par_champ[champ["famille"]][1] += 1
    return par_groupe, par_champ


def jetons(usage):
    """(entrée, sortie, total) d'un objet usage, quelle que soit sa forme exacte."""
    if not isinstance(usage, dict):
        return 0, 0, 0

    def nombre(*cles):
        for cle in cles:
            valeur = usage.get(cle)
            if type(valeur) in (int, float):
                return valeur
        return 0

    entree = nombre("input_tokens", "prompt_tokens")
    sortie = nombre("output_tokens", "completion_tokens")
    return entree, sortie, nombre("total_tokens") or entree + sortie


def statistiques(valeurs):
    if not valeurs:
        return None
    valeurs = sorted(valeurs)
    p90 = statistics.quantiles(valeurs, n=10)[-1] if len(valeurs) > 1 else valeurs[0]
    return {"n": len(valeurs), "moyenne": statistics.fmean(valeurs), "mediane": statistics.median(valeurs),
            "p90": p90, "max": valeurs[-1]}


def consommation(documents, lignes, attendus):
    appels = [appel for doc in documents for appel in (lignes[doc["fichier"]].get("appels") or [])]
    par_doc = {}
    for doc in documents:
        total = [0, 0, 0, 0]
        for appel in lignes[doc["fichier"]].get("appels") or []:
            entree, sortie, somme = jetons(appel.get("usage"))
            total = [total[0] + entree, total[1] + sortie, total[2] + somme, total[3] + 1]
        par_doc[doc["fichier"]] = (doc["type_attendu"], total)
    latences = {op: statistiques([a["duree"] for a in appels if a.get("operation") == op and "duree" in a])
                for op in sorted({a.get("operation") for a in appels if a.get("operation")})}
    durees = statistiques([lignes[d["fichier"]]["duree"] for d in documents if "duree" in lignes[d["fichier"]]])
    sommes = [sum(t[i] for _, t in par_doc.values()) for i in range(4)]
    moyennes_type = defaultdict(list)
    for nature, total in par_doc.values():
        moyennes_type[nature].append(total)
    globale = [s / len(par_doc) for s in sommes] if par_doc else [0, 0, 0, 0]
    estimation = [0.0, 0.0, 0.0, 0.0]
    for nature, nombre in Counter(a["types"][0] for a in attendus).items():
        series = moyennes_type.get(nature)
        moyenne = [sum(t[i] for t in series) / len(series) for i in range(4)] if series else globale
        estimation = [e + m * nombre for e, m in zip(estimation, moyenne)]
    return {"latences": latences, "durees": durees, "jetons": sommes[:3], "appels": sommes[3],
            "estimation": estimation, "documents_lot": len(attendus)}


def noter(attendu, lignes):
    """Compare chaque document traité à son corrigé. Les documents absents des résultats sont ignorés."""
    references = attendu["documents"]
    documents = [comparer_document(ref, lignes[ref["fichier"]]) for ref in references if ref["fichier"] in lignes]
    confusion = Counter((d["type_attendu"], d["type_obtenu"]) for d in documents)
    champs = [c for d in documents for c in d["champs"]]
    qr = [d["qr"] for d in documents if d["qr"]]
    statuts = [d["statut"] for d in documents if d["statut"]]
    par_groupe, par_champ = agreger(documents)
    empreintes = [d["fichier"] for d in documents
                  if lignes[d["fichier"]].get("empreinte") not in (None, d["attendu"]["empreinte"])]
    return {
        "documents": documents, "attendus": len(references), "traites": len(documents),
        "erreurs": [d for d in documents if d["type_obtenu"] == "erreur"],
        "tri": score(sum(d["tri_juste"] for d in documents), len(documents)),
        "champs": score(sum(c["juste"] for c in champs), len(champs)),
        "qr": score(sum(q["juste"] for q in qr), len(qr)),
        "statut": score(sum(s["juste"] for s in statuts), len(statuts)),
        "confusion": confusion, "par_groupe": par_groupe, "par_champ": par_champ,
        "consommation": consommation(documents, lignes, references), "empreintes": empreintes,
        "modeles": sorted({l.get("modele") for l in lignes.values() if l.get("modele")}),
    }


def ecarts(bilan):
    liste = []
    for doc in bilan["documents"]:
        nom = doc["fichier"]
        if doc["erreur"]:
            liste.append((nom, "erreur du banc", "", doc["erreur"]))
        if not doc["tri_juste"]:
            liste.append((nom, "type", " ou ".join(doc["attendu"]["types"]), doc["type_obtenu"]))
        for champ in doc["champs"]:
            if not champ["juste"]:
                liste.append((nom, champ["champ"], champ["attendu"], champ["obtenu"]))
        if doc["qr"] and not doc["qr"]["juste"]:
            attendu, obtenu = doc["qr"]["attendu"] or {}, doc["qr"]["obtenu"] or {}
            for cle in CHAMPS_QR:
                if attendu.get(cle) != obtenu.get(cle):
                    liste.append((nom, f"qr.{cle}", attendu.get(cle), obtenu.get(cle)))
        if doc["statut"] and not doc["statut"]["juste"] and doc["tri_juste"]:
            liste.append((nom, "statut", doc["statut"]["attendu"], doc["statut"]["obtenu"]))
    return liste


# ---------------------------------------------------------------- Mise en forme

def cellule(valeur):
    if isinstance(valeur, list):
        valeur = " / ".join("null" if v is None else str(v) for v in valeur)
    texte = "null" if valeur is None else str(valeur)
    return " ".join(texte.split()).replace("|", "\\|")[:160]


def tableau(entetes, lignes):
    sortie = ["| " + " | ".join(entetes) + " |", "|" + " --- |" * len(entetes)]
    sortie += ["| " + " | ".join(cellule(v) for v in ligne) + " |" for ligne in lignes]
    return "\n".join(sortie)


def cout(entree, sortie, prix):
    if not prix:
        return None
    return entree / 1e6 * prix[0] + sortie / 1e6 * prix[1]


def rang_latence(nom, s):
    return [nom, s["n"]] + [f"{s[cle]:.2f}" for cle in ("moyenne", "mediane", "p90", "max")]


def section_consommation(bilan, prix):
    c = bilan["consommation"]
    lignes = ["## Latence", ""]
    rangs = [rang_latence(op, s) for op, s in c["latences"].items() if s]
    if c["durees"]:
        rangs.append(rang_latence("document complet", c["durees"]))
    lignes += [tableau(["Opération", "Appels", "Moyenne (s)", "Médiane (s)", "P90 (s)", "Max (s)"], rangs), ""]
    entree, sortie, total = c["jetons"]
    est = c["estimation"]
    lignes += ["## Jetons et extrapolation", "",
               f"Appels réussis ou non : {c['appels']}. Jetons lus dans le champ `usage` des réponses.", "",
               tableau(["", "Appels", "Entrée", "Sortie", "Total"],
                       [[f"Ce passage ({bilan['traites']} documents)", c["appels"], entree, sortie, total],
                        [f"Estimation pour {c['documents_lot']} documents", round(est[3]), round(est[0]),
                         round(est[1]), round(est[2])]]), "",
               "L'estimation applique la moyenne observée par type attendu au nombre de documents de ce type "
               "dans le lot complet (moyenne générale si un type manque).", ""]
    if prix:
        lignes += [f"Coût avec {prix[0]} par million de jetons d'entrée et {prix[1]} en sortie : "
                   f"{cout(entree, sortie, prix):.4f} pour ce passage, environ {cout(est[0], est[1], prix):.2f} "
                   f"pour {c['documents_lot']} documents (même unité que les prix saisis).", ""]
    else:
        lignes += ["Coût : ajoutez `--prix-entree` et `--prix-sortie` (prix par million de jetons) "
                   "pour l'estimer.", ""]
    return lignes


def rapport_markdown(bilan, prix=None):
    lignes = ["# Rapport du banc d'essai", "",
              f"Modèle : {', '.join(bilan['modeles']) or 'inconnu'}. Documents traités : {bilan['traites']} sur "
              f"{bilan['attendus']} attendus. Erreurs du banc : {len(bilan['erreurs'])}.", ""]
    if bilan["empreintes"]:
        lignes += [f"Attention : {len(bilan['empreintes'])} PDF ne correspondent pas à l'empreinte du corrigé "
                   f"({', '.join(bilan['empreintes'][:10])}). Régénérez le lot ou relancez le banc.", ""]
    lignes += ["## Résumé", "", tableau(["Mesure", "Justes", "Total", "Taux"], [
        [nom, bilan[cle]["justes"], bilan[cle]["total"], pourcent(bilan[cle])]
        for nom, cle in (("Tri (type accepté)", "tri"), ("Champs extraits", "champs"),
                         ("Lecture du QR (fiches facture)", "qr"), ("Statut", "statut"))]), "",
               "Les champs sont notés seulement quand le type obtenu est accepté. Le statut est comparé au "
               "statut attendu pour le type obtenu ; un type refusé compte aussi comme statut faux.", "",
               "## Matrice de confusion du tri", "",
               "Lignes : type attendu principal. Colonnes : type obtenu. "
               "Un piège peut accepter un second type.", ""]
    rangs = [[attendu] + [bilan["confusion"].get((attendu, obtenu), 0) for obtenu in OBTENUS]
             for attendu in NATURES if any(bilan["confusion"].get((attendu, o)) for o in OBTENUS)]
    lignes += [tableau(["Attendu \\ obtenu"] + list(OBTENUS), rangs), ""]
    champs = [[champ, j, t, pourcent(score(j, t))] for champ, (j, t) in sorted(bilan["par_champ"].items())]
    lignes += ["## Justesse par champ", "", tableau(["Champ", "Justes", "Total", "Taux"], champs), ""]
    for dimension in ("type", "catégorie", "langue", "gabarit", "étiquette"):
        rangs = [[valeur] + [x for mesure in ("tri", "champs", "statut")
                             for x in (pourcent(score(*g[mesure])), f"{g[mesure][0]}/{g[mesure][1]}")]
                 for (dim, valeur), g in sorted(bilan["par_groupe"].items()) if dim == dimension]
        lignes += [f"## Par {dimension}", "",
                   tableau([dimension.capitalize(), "Tri", "", "Champs", "", "Statut", ""], rangs), ""]
    lignes += section_consommation(bilan, prix)
    liste = ecarts(bilan)
    lignes += [f"## Écarts ({len(liste)})", ""]
    lignes += [tableau(["Document", "Champ", "Attendu", "Obtenu"], liste) if liste else "Aucun écart.", ""]
    return "\n".join(lignes)


def resume(bilan, prix=None):
    c = bilan["consommation"]
    lignes = [f"Documents traités : {bilan['traites']}/{bilan['attendus']} · "
              f"erreurs du banc : {len(bilan['erreurs'])}"]
    for nom, cle in (("Tri", "tri"), ("Champs", "champs"), ("QR", "qr"), ("Statut", "statut")):
        lignes.append(f"{nom:7} {bilan[cle]['justes']}/{bilan[cle]['total']} ({pourcent(bilan[cle])})")
    entree, sortie = c["estimation"][:2]
    lignes.append(f"Jetons : entrée {c['jetons'][0]}, sortie {c['jetons'][1]} · estimation pour "
                  f"{c['documents_lot']} documents : entrée {round(entree)}, sortie {round(sortie)}")
    if prix:
        lignes.append(f"Coût estimé pour {c['documents_lot']} documents : {cout(entree, sortie, prix):.2f}")
    return "\n".join(lignes)


def principal(arguments=None):
    parseur = argparse.ArgumentParser(description="Note un passage du banc d'essai.")
    parseur.add_argument("--lot", default=str(ICI / "lot"), help="Dossier contenant attendu.json")
    parseur.add_argument("--resultats", default=str(ICI / "sortie" / "resultats.jsonl"))
    parseur.add_argument("--sortie", default=str(ICI / "sortie" / "rapport.md"))
    parseur.add_argument("--prix-entree", type=float, help="Prix par million de jetons d'entrée")
    parseur.add_argument("--prix-sortie", type=float, help="Prix par million de jetons de sortie")
    options = parseur.parse_args(arguments)
    if (options.prix_entree is None) != (options.prix_sortie is None):
        parseur.error("Indiquez les deux prix, ou aucun.")
    prix = (options.prix_entree, options.prix_sortie) if options.prix_entree is not None else None
    bilan = noter(charger_attendu(options.lot), charger_resultats(options.resultats))
    if not bilan["traites"]:
        print("Aucun résultat à noter. Lancez d'abord essais/banc.py.")
        return bilan
    sortie = Path(options.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(rapport_markdown(bilan, prix) + "\n", encoding="utf-8")
    print(resume(bilan, prix))
    print(f"Rapport détaillé : {sortie}")
    return bilan


if __name__ == "__main__":
    principal()

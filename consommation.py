"""Consommation du modèle : jetons et coût de chaque appel (PRD §7, étape E1).

Chaque appel au modèle est noté dans une petite base SQLite : opération (tri ou extraction),
modèle, jetons, durée, résultat. Aucun contenu de document n'y entre : le document n'est
repéré que par l'empreinte SHA-256 de son PDF.

Les prix ne sont jamais devinés : vous les saisissez depuis la page tarifaire du fournisseur.
Ils sont datés, et chaque appel est compté au tarif valable le jour de l'appel.

    python consommation.py tarif --modele gpt-6-luna --entree 1.25 --cache 0.125 --sortie 10 \\
        --devise USD --source https://…           prix par million de jetons
    python consommation.py tarifs                 liste les tarifs saisis
    python consommation.py rapport [--depuis AAAA-MM-JJ]

La base se trouve dans donnees/consommation.db (ignoré par git), ou dans le dossier BFIA_DONNEES.
"""
import argparse
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from modele import ErreurModele


OPERATIONS = {"decisions": "tri", "responses": "extraction"}
MILLION = Decimal(1_000_000)
VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS tarifs (
    id INTEGER PRIMARY KEY,
    fournisseur TEXT NOT NULL, modele TEXT NOT NULL,
    entree TEXT NOT NULL, cache TEXT NOT NULL, sortie TEXT NOT NULL,
    devise TEXT NOT NULL, depuis TEXT NOT NULL, source TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS appels_modele (
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL, document TEXT, entreprise TEXT, utilisateur TEXT,
    profil TEXT NOT NULL, fournisseur TEXT NOT NULL, modele TEXT NOT NULL, operation TEXT NOT NULL,
    statut INTEGER NOT NULL, duree REAL NOT NULL,
    jetons_entree INTEGER, jetons_cache INTEGER, jetons_sortie INTEGER, jetons_raisonnement INTEGER,
    usage_brut TEXT
);
CREATE INDEX IF NOT EXISTS appels_date ON appels_modele (date);
"""


def chemin_base():
    dossier = os.environ.get("BFIA_DONNEES") or Path(__file__).parent / "donnees"
    return Path(dossier) / "consommation.db"


def ouvrir(chemin=None):
    chemin = Path(chemin or chemin_base())
    chemin.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = sqlite3.connect(chemin, timeout=5)
    base.row_factory = sqlite3.Row
    if base.execute("PRAGMA user_version").fetchone()[0] < VERSION:
        base.execute("PRAGMA journal_mode=WAL")
        base.executescript(SCHEMA)
        base.execute(f"PRAGMA user_version = {VERSION}")
    return base


def entier(valeur):
    return valeur if type(valeur) is int and valeur >= 0 else None


def lire_usage(usage):
    """Jetons d'une réponse. Accepte le format « responses » (input_tokens…) et le format
    « chat » (prompt_tokens…). Un champ absent reste vide (None), jamais inventé."""
    if not isinstance(usage, dict):
        return {"jetons_entree": None, "jetons_cache": None, "jetons_sortie": None, "jetons_raisonnement": None}
    entree = usage.get("input_tokens", usage.get("prompt_tokens"))
    sortie = usage.get("output_tokens", usage.get("completion_tokens"))
    details_entree = usage.get("input_tokens_details") or usage.get("prompt_tokens_details") or {}
    details_sortie = usage.get("output_tokens_details") or usage.get("completion_tokens_details") or {}
    return {
        "jetons_entree": entier(entree),
        "jetons_cache": entier(details_entree.get("cached_tokens")) if isinstance(details_entree, dict) else None,
        "jetons_sortie": entier(sortie),
        "jetons_raisonnement": (entier(details_sortie.get("reasoning_tokens"))
                                if isinstance(details_sortie, dict) else None),
    }


def tarif_du_jour(base, modele, jour):
    return base.execute("SELECT * FROM tarifs WHERE modele = ? AND depuis <= ? ORDER BY depuis DESC, id DESC "
                        "LIMIT 1", (modele, jour)).fetchone()


def cout(appel, tarif):
    """Coût d'un appel en devise du tarif. Les jetons en cache sont comptés au prix du cache ;
    les jetons de raisonnement sont déjà inclus dans les jetons de sortie."""
    if tarif is None or appel["jetons_entree"] is None or appel["jetons_sortie"] is None:
        return None
    cache = appel["jetons_cache"] or 0
    total = ((appel["jetons_entree"] - cache) * Decimal(tarif["entree"]) + cache * Decimal(tarif["cache"])
             + appel["jetons_sortie"] * Decimal(tarif["sortie"]))
    return total / MILLION


class Journal:
    """Écrit les appels dans la base. Une panne du journal ne bloque jamais un traitement."""

    def __init__(self, chemin=None):
        self.chemin = chemin

    def noter(self, appel):
        try:
            with ouvrir(self.chemin) as base:
                base.execute(
                    "INSERT INTO appels_modele (date, document, entreprise, utilisateur, profil, fournisseur, "
                    "modele, operation, statut, duree, jetons_entree, jetons_cache, jetons_sortie, "
                    "jetons_raisonnement, usage_brut) VALUES (:date, :document, :entreprise, :utilisateur, "
                    ":profil, :fournisseur, :modele, :operation, :statut, :duree, :jetons_entree, "
                    ":jetons_cache, :jetons_sortie, :jetons_raisonnement, :usage_brut)", appel)
                tarif = tarif_du_jour(base, appel["modele"], appel["date"][:10])
            base.close()
            return cout(appel, tarif), tarif["devise"] if tarif else None
        except (sqlite3.Error, OSError) as erreur:
            print(f"Consommation non enregistrée : {type(erreur).__name__}.", flush=True)
            return None, None


class Mesure:
    """Enveloppe l'appel au modèle (le « poster » de modele.py) et note chaque appel.
    Ne garde ni le corps de la requête, ni la réponse, ni la clé."""

    def __init__(self, poster, journal, document=None, profil="defaut", fournisseur="openai",
                 entreprise=None, utilisateur=None, horloge=time.perf_counter):
        self.poster, self.journal, self.horloge = poster, journal, horloge
        self.contexte = {"document": document, "profil": profil, "fournisseur": fournisseur,
                         "entreprise": entreprise, "utilisateur": utilisateur}
        self.appels = []

    def __call__(self, operation, corps, cle):
        debut = self.horloge()
        usage, statut = None, 200
        try:
            reponse = self.poster(operation, corps, cle)
            usage = reponse.get("usage") if isinstance(reponse, dict) else None
            return reponse
        except ErreurModele as erreur:
            statut = erreur.statut or 502
            raise
        except Exception:
            statut = 502
            raise
        finally:
            appel = self.contexte | lire_usage(usage) | {
                "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "modele": str(corps.get("model", "inconnu")) if isinstance(corps, dict) else "inconnu",
                "operation": OPERATIONS.get(operation, operation), "statut": statut,
                "duree": round(self.horloge() - debut, 3),
                "usage_brut": json.dumps(usage, default=str)[:4000] if usage else None,
            }
            montant, devise = self.journal.noter(appel)
            self.appels.append(appel | {"cout": montant, "devise": devise})

    def resume(self):
        """Ce que ce document a consommé, pour l'afficher avec la fiche."""
        total = {"appels": len(self.appels)}
        for champ in ("jetons_entree", "jetons_cache", "jetons_sortie", "jetons_raisonnement"):
            valeurs = [appel[champ] for appel in self.appels if appel[champ] is not None]
            total[champ] = sum(valeurs) if valeurs else None
        couts = [appel["cout"] for appel in self.appels]
        devises = {appel["devise"] for appel in self.appels}
        complet = self.appels and None not in couts and len(devises) == 1
        total["cout"] = str(sum(couts).quantize(Decimal("0.000001"))) if complet else None
        total["devise"] = devises.pop() if complet else None
        total["detail"] = [{"operation": a["operation"], "modele": a["modele"], "statut": a["statut"],
                            "jetons_entree": a["jetons_entree"], "jetons_sortie": a["jetons_sortie"],
                            "duree": a["duree"]} for a in self.appels]
        return total


def rapport(depuis=None, chemin=None):
    """Totaux par modèle et par opération, avec le coût moyen par document."""
    if not Path(chemin or chemin_base()).exists():
        return {"lignes": [], "total": None, "sans_tarif": 0, "depuis": depuis}
    with ouvrir(chemin) as base:
        appels = base.execute("SELECT * FROM appels_modele WHERE date >= ? ORDER BY date",
                              (depuis or "",)).fetchall()
        tarifs = {}
        groupes = defaultdict(lambda: {"appels": 0, "erreurs": 0, "documents": set(), "jetons_entree": 0,
                                       "jetons_cache": 0, "jetons_sortie": 0, "cout": Decimal(0),
                                       "devises": set(), "sans_tarif": 0})
        documents, sans_tarif, total_cout, devises = set(), 0, Decimal(0), set()
        for appel in appels:
            cle_tarif = (appel["modele"], appel["date"][:10])
            if cle_tarif not in tarifs:
                tarifs[cle_tarif] = tarif_du_jour(base, *cle_tarif)
            tarif = tarifs[cle_tarif]
            groupe = groupes[(appel["modele"], appel["operation"])]
            groupe["appels"] += 1
            groupe["erreurs"] += appel["statut"] != 200
            if appel["document"]:
                groupe["documents"].add(appel["document"])
                documents.add(appel["document"])
            for champ in ("jetons_entree", "jetons_cache", "jetons_sortie"):
                groupe[champ] += appel[champ] or 0
            montant = cout(appel, tarif)
            if montant is None:
                if appel["statut"] == 200:
                    groupe["sans_tarif"] += 1
                    sans_tarif += 1
                continue
            groupe["cout"] += montant
            groupe["devises"].add(tarif["devise"])
            total_cout += montant
            devises.add(tarif["devise"])
    base.close()
    # Des montants en devises différentes ne s'additionnent pas : le total reste alors vide.
    lignes = [{"modele": modele, "operation": operation, "appels": g["appels"], "erreurs": g["erreurs"],
               "documents": len(g["documents"]), "jetons_entree": g["jetons_entree"],
               "jetons_cache": g["jetons_cache"], "jetons_sortie": g["jetons_sortie"],
               "cout": arrondi(g["cout"]) if len(g["devises"]) == 1 else None,
               "devise": "/".join(sorted(g["devises"])) or None,
               "sans_tarif": g["sans_tarif"]}
              for (modele, operation), g in sorted(groupes.items())]
    moyen = total_cout / len(documents) if documents and len(devises) == 1 else None
    total = {"appels": len(appels), "documents": len(documents),
             "cout": arrondi(total_cout) if len(devises) == 1 else None,
             "devise": "/".join(sorted(devises)) or None, "cout_moyen_document": arrondi(moyen)}
    return {"lignes": lignes, "total": total, "sans_tarif": sans_tarif, "depuis": depuis}


def arrondi(montant):
    return None if montant is None else str(montant.quantize(Decimal("0.000001")))


def prix(texte):
    try:
        valeur = Decimal(texte)
    except InvalidOperation:
        raise argparse.ArgumentTypeError("prix décimal attendu, par exemple 1.25") from None
    if not valeur.is_finite() or valeur < 0:
        raise argparse.ArgumentTypeError("prix positif attendu")
    return str(valeur)


def jour(texte):
    try:
        return date.fromisoformat(texte).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError("date AAAA-MM-JJ attendue") from None


def ajouter_tarif(modele, entree, cache, sortie, devise, source, fournisseur="openai", depuis=None, chemin=None):
    with ouvrir(chemin) as base:
        base.execute("INSERT INTO tarifs (fournisseur, modele, entree, cache, sortie, devise, depuis, source) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (fournisseur, modele, entree, cache, sortie,
                                                         devise.upper(), depuis or date.today().isoformat(),
                                                         source))
    base.close()


def principal(arguments=None):
    lecteur = argparse.ArgumentParser(description="Consommation et coût du modèle")
    actions = lecteur.add_subparsers(dest="action", required=True)
    tarif = actions.add_parser("tarif", help="saisir un prix par million de jetons")
    tarif.add_argument("--modele", required=True)
    tarif.add_argument("--fournisseur", default="openai")
    for champ in ("entree", "cache", "sortie"):
        tarif.add_argument("--" + champ, required=True, type=prix)
    tarif.add_argument("--devise", required=True, choices=("USD", "CHF", "EUR"), type=str.upper)
    tarif.add_argument("--source", required=True, help="lien vers la page tarifaire officielle")
    tarif.add_argument("--depuis", type=jour, help="date d'effet (aujourd'hui par défaut)")
    actions.add_parser("tarifs", help="lister les tarifs saisis")
    resume = actions.add_parser("rapport", help="totaux par modèle et opération")
    resume.add_argument("--depuis", type=jour)
    options = lecteur.parse_args(arguments)

    if options.action == "tarif":
        ajouter_tarif(options.modele, options.entree, options.cache, options.sortie, options.devise,
                      options.source, options.fournisseur, options.depuis)
        print(f"Tarif enregistré pour {options.modele} (par million de jetons, {options.devise}).")
    elif options.action == "tarifs":
        with ouvrir() as base:
            lignes = base.execute("SELECT * FROM tarifs ORDER BY modele, depuis").fetchall()
        base.close()
        if not lignes:
            print("Aucun tarif saisi.")
        for t in lignes:
            print(f"{t['depuis']}  {t['fournisseur']}/{t['modele']}  entrée {t['entree']}  cache {t['cache']}  "
                  f"sortie {t['sortie']} {t['devise']}/M  ({t['source']})")
    else:
        donnees = rapport(options.depuis)
        if not donnees["lignes"]:
            print("Aucun appel enregistré.")
            return
        print(f"{'modèle':<16}{'opération':<12}{'appels':>7}{'docs':>6}{'entrée':>10}{'cache':>8}{'sortie':>9}"
              f"{'coût':>14}")
        for ligne in donnees["lignes"]:
            print(f"{ligne['modele']:<16}{ligne['operation']:<12}{ligne['appels']:>7}{ligne['documents']:>6}"
                  f"{ligne['jetons_entree']:>10}{ligne['jetons_cache']:>8}{ligne['jetons_sortie']:>9}"
                  f"{(ligne['cout'] or '—'):>10} {ligne['devise'] or ''}")
        total = donnees["total"]
        print(f"\n{total['appels']} appels · {total['documents']} documents · coût {total['cout'] or '—'} "
              f"{total['devise'] or ''} · coût moyen par document {total['cout_moyen_document'] or '—'}")
        if donnees["sans_tarif"]:
            print(f"{donnees['sans_tarif']} appel(s) sans tarif : saisissez-le avec « python consommation.py tarif ».",
                  file=sys.stderr)


if __name__ == "__main__":
    principal()

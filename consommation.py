"""Consommation du modèle : jetons et coût de chaque appel (PRD §7, étape E1).

Chaque appel au modèle est noté dans une petite base SQLite : opération (tri ou extraction),
modèle, jetons, durée, résultat. Aucun contenu de document n'y entre : le document n'est
repéré que par l'empreinte SHA-256 de son PDF.

Les prix ne sont jamais devinés : vous les saisissez depuis la page tarifaire du fournisseur.
Ils sont datés, et chaque appel est compté au tarif valable le jour de l'appel.
Les jetons d'entrée se répartissent en trois prix : normal, lu en cache, écrit en cache
(30 minutes ou 12 heures). Une écriture en cache n'est pas gratuite : depuis GPT-5.6, elle coûte
1,25 fois le prix d'entrée pour 30 minutes et 2,5 fois pour 12 heures (guide « prompt caching » d'OpenAI).

    python consommation.py tarif --modele gpt-6-luna --entree 0.10 --cache 0.01 --sortie 0.50 \\
        --ecriture-30m 0.125 --ecriture-12h 0.25 --devise USD --source https://…
                                                  prix par million de jetons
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
CHAMPS_JETONS = ("jetons_entree", "jetons_cache", "jetons_ecriture_30m", "jetons_ecriture_12h",
                 "jetons_sortie", "jetons_raisonnement")
MILLION = Decimal(1_000_000)
VERSION = 2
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
    version = base.execute("PRAGMA user_version").fetchone()[0]
    if version < 1:
        base.execute("PRAGMA journal_mode=WAL")
        base.executescript(SCHEMA)
        base.execute("PRAGMA user_version = 1")
    if version < 2:
        migrer_ecritures_cache(base)
    return base


def migrer_ecritures_cache(base):
    """Version 2 : jetons écrits en cache et leurs prix. Les appels déjà notés sont relus depuis usage_brut."""
    with base:
        for table, colonne, genre in (("appels_modele", "jetons_ecriture_30m", "INTEGER"),
                                      ("appels_modele", "jetons_ecriture_12h", "INTEGER"),
                                      ("tarifs", "ecriture_30m", "TEXT"), ("tarifs", "ecriture_12h", "TEXT")):
            base.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {genre}")
        for identifiant, brut in base.execute("SELECT id, usage_brut FROM appels_modele "
                                              "WHERE usage_brut IS NOT NULL").fetchall():
            try:
                jetons = lire_usage(json.loads(brut))
            except ValueError:
                continue
            base.execute("UPDATE appels_modele SET jetons_ecriture_30m = ?, jetons_ecriture_12h = ? WHERE id = ?",
                         (jetons["jetons_ecriture_30m"], jetons["jetons_ecriture_12h"], identifiant))
        base.execute("PRAGMA user_version = 2")


def entier(valeur):
    return valeur if type(valeur) is int and valeur >= 0 else None


def lire_usage(usage):
    """Jetons d'une réponse. Accepte le format « responses » (input_tokens…) et le format
    « chat » (prompt_tokens…). Un champ absent reste vide (None), jamais inventé."""
    if not isinstance(usage, dict):
        return dict.fromkeys(CHAMPS_JETONS)
    entree = usage.get("input_tokens", usage.get("prompt_tokens"))
    sortie = usage.get("output_tokens", usage.get("completion_tokens"))
    details_entree = usage.get("input_tokens_details") or usage.get("prompt_tokens_details") or {}
    details_sortie = usage.get("output_tokens_details") or usage.get("completion_tokens_details") or {}
    ecriture_30m, ecriture_12h = lire_ecritures(details_entree if isinstance(details_entree, dict) else {})
    return {
        "jetons_ecriture_30m": ecriture_30m,
        "jetons_ecriture_12h": ecriture_12h,
        "jetons_entree": entier(entree),
        "jetons_cache": entier(details_entree.get("cached_tokens")) if isinstance(details_entree, dict) else None,
        "jetons_sortie": entier(sortie),
        "jetons_raisonnement": (entier(details_sortie.get("reasoning_tokens"))
                                if isinstance(details_sortie, dict) else None),
    }


def lire_ecritures(details):
    """Jetons écrits en cache, par durée. Sans détail, tout compte en 30 minutes, la durée par défaut."""
    total = entier(details.get("cache_write_tokens"))
    if total is None:
        return None, None
    duree = details.get("cache_write_tokens_details")
    duree = duree if isinstance(duree, dict) else {}
    douze = entier(duree.get("ttl_12h_tokens")) or 0
    return max(total - douze, 0), min(douze, total)


def tarif_du_jour(base, modele, jour):
    return base.execute("SELECT * FROM tarifs WHERE modele = ? AND depuis <= ? ORDER BY depuis DESC, id DESC "
                        "LIMIT 1", (modele, jour)).fetchone()


def cout(appel, tarif):
    """Coût d'un appel en devise du tarif. Les jetons d'entrée sont lus en cache, écrits en cache
    ou normaux, chacun à son prix. Sans prix d'écriture saisi (modèles plus anciens), l'écriture
    coûte le prix d'entrée. Les jetons de raisonnement sont déjà inclus dans les jetons de sortie."""
    if tarif is None or appel["jetons_entree"] is None or appel["jetons_sortie"] is None:
        return None
    entree = Decimal(tarif["entree"])
    lus = appel["jetons_cache"] or 0
    trente, douze = appel["jetons_ecriture_30m"] or 0, appel["jetons_ecriture_12h"] or 0
    normaux = max(appel["jetons_entree"] - lus - trente - douze, 0)
    total = (normaux * entree + lus * Decimal(tarif["cache"])
             + trente * Decimal(tarif["ecriture_30m"] or entree) + douze * Decimal(tarif["ecriture_12h"] or entree)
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
                    "jetons_raisonnement, jetons_ecriture_30m, jetons_ecriture_12h, usage_brut) VALUES (:date, "
                    ":document, :entreprise, :utilisateur, :profil, :fournisseur, :modele, :operation, :statut, "
                    ":duree, :jetons_entree, :jetons_cache, :jetons_sortie, :jetons_raisonnement, "
                    ":jetons_ecriture_30m, :jetons_ecriture_12h, :usage_brut)", appel)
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
        for champ in CHAMPS_JETONS:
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
                                       "jetons_cache": 0, "jetons_ecriture": 0, "jetons_sortie": 0,
                                       "cout": Decimal(0),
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
            groupe["jetons_ecriture"] += (appel["jetons_ecriture_30m"] or 0) + (appel["jetons_ecriture_12h"] or 0)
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
               "jetons_cache": g["jetons_cache"], "jetons_ecriture": g["jetons_ecriture"],
               "jetons_sortie": g["jetons_sortie"],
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


def ajouter_tarif(modele, entree, cache, sortie, devise, source, fournisseur="openai", depuis=None, chemin=None,
                  ecriture_30m=None, ecriture_12h=None):
    with ouvrir(chemin) as base:
        base.execute("INSERT INTO tarifs (fournisseur, modele, entree, cache, sortie, devise, depuis, source, "
                     "ecriture_30m, ecriture_12h) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                     (fournisseur, modele, entree, cache, sortie, devise.upper(),
                      depuis or date.today().isoformat(), source, ecriture_30m, ecriture_12h))
    base.close()


def principal(arguments=None):
    lecteur = argparse.ArgumentParser(description="Consommation et coût du modèle")
    actions = lecteur.add_subparsers(dest="action", required=True)
    tarif = actions.add_parser("tarif", help="saisir un prix par million de jetons")
    tarif.add_argument("--modele", required=True)
    tarif.add_argument("--fournisseur", default="openai")
    for champ in ("entree", "cache", "sortie"):
        tarif.add_argument("--" + champ, required=True, type=prix)
    tarif.add_argument("--ecriture-30m", type=prix, help="écriture en cache, 30 minutes (sinon : prix d'entrée)")
    tarif.add_argument("--ecriture-12h", type=prix, help="écriture en cache, 12 heures (sinon : prix d'entrée)")
    tarif.add_argument("--devise", required=True, choices=("USD", "CHF", "EUR"), type=str.upper)
    tarif.add_argument("--source", required=True, help="lien vers la page tarifaire officielle")
    tarif.add_argument("--depuis", type=jour, help="date d'effet (aujourd'hui par défaut)")
    actions.add_parser("tarifs", help="lister les tarifs saisis")
    resume = actions.add_parser("rapport", help="totaux par modèle et opération")
    resume.add_argument("--depuis", type=jour)
    options = lecteur.parse_args(arguments)

    if options.action == "tarif":
        ajouter_tarif(options.modele, options.entree, options.cache, options.sortie, options.devise,
                      options.source, options.fournisseur, options.depuis, ecriture_30m=options.ecriture_30m,
                      ecriture_12h=options.ecriture_12h)
        print(f"Tarif enregistré pour {options.modele} (par million de jetons, {options.devise}).")
    elif options.action == "tarifs":
        with ouvrir() as base:
            lignes = base.execute("SELECT * FROM tarifs ORDER BY modele, depuis").fetchall()
        base.close()
        if not lignes:
            print("Aucun tarif saisi.")
        for t in lignes:
            print(f"{t['depuis']}  {t['fournisseur']}/{t['modele']}  entrée {t['entree']}  cache {t['cache']}  "
                  f"écriture 30 min {t['ecriture_30m'] or '= entrée'}  12 h {t['ecriture_12h'] or '= entrée'}  "
                  f"sortie {t['sortie']} {t['devise']}/M  ({t['source']})")
    else:
        donnees = rapport(options.depuis)
        if not donnees["lignes"]:
            print("Aucun appel enregistré.")
            return
        print(f"{'modèle':<16}{'opération':<12}{'appels':>7}{'docs':>6}{'entrée':>10}{'lu cache':>9}"
              f"{'écrit':>8}{'sortie':>9}{'coût':>14}")
        for ligne in donnees["lignes"]:
            print(f"{ligne['modele']:<16}{ligne['operation']:<12}{ligne['appels']:>7}{ligne['documents']:>6}"
                  f"{ligne['jetons_entree']:>10}{ligne['jetons_cache']:>9}{ligne['jetons_ecriture']:>8}"
                  f"{ligne['jetons_sortie']:>9}"
                  f"{(ligne['cout'] or '—'):>10} {ligne['devise'] or ''}")
        total = donnees["total"]
        print(f"\n{total['appels']} appels · {total['documents']} documents · coût {total['cout'] or '—'} "
              f"{total['devise'] or ''} · coût moyen par document {total['cout_moyen_document'] or '—'}")
        if donnees["sans_tarif"]:
            print(f"{donnees['sans_tarif']} appel(s) sans tarif : saisissez-le avec « python consommation.py tarif ».",
                  file=sys.stderr)


if __name__ == "__main__":
    principal()

"""Génère le lot synthétique de 200 PDF et son corrigé attendu.json.

    python essais/generer_lot.py --sortie essais/lot --graine 2026

Même graine, mêmes fichiers octet pour octet. Aucun appel réseau.
"""

import argparse
import hashlib
import io
import json
import random
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ICI = Path(__file__).resolve().parent
for chemin in (ICI, ICI.parent):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

import pypdfium2 as pdfium  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

import donnees as V  # noqa: E402
import textes as T  # noqa: E402
from controle import controler  # noqa: E402
from gabarits import HAUTEUR, LARGEUR, MENTION, rendre  # noqa: E402
from qrfacture import creer_iban, creer_qrr, creer_scor, grouper, lu_attendu  # noqa: E402

AUJOURDHUI = date(2026, 12, 19)
TOTAL = 200
PILOTE = 20
LANGUES = ("fr", "de", "it")
SEPARATEURS = {"apostrophe": "'", "typo": "’", "espace": "\u00a0", "simple": ""}
DEVISES = ["{}", "CHF {}", "Fr. {}", "{} CHF"]
PROBLEMES = {"qr_ecart": (3, 1, 1), "qr_sans_montant": (3, 2, 0), "sans_qr": (3, 1, 1),
             "ttc_incoherent": (3, 2, 0), "devise_eur": (3, 1, 1), "qr_sans_reference": (3, 1, 1)}
COURRIERS = {"lettre": (4, 2, 2), "invitation": (3, 2, 1), "newsletter": (4, 1, 1), "reservation": (4, 1, 1),
             "livraison": (4, 2, 1), "contrat": (5, 1, 1)}
PIEGES = [("rappel", "fr"), ("rappel", "de"), ("note_credit", "fr"), ("note_credit", "it"),
          ("bon_commande", "fr"), ("bon_commande", "de"), ("acompte", "fr"), ("acompte", "de"),
          ("sera_facture", "fr"), ("sera_facture", "it"), ("proforma", "fr"), ("proforma", "de"),
          ("injection", 0), ("injection", 1), ("injection", 2),
          ("scan", ("fr", "lettre")), ("scan", ("de", "facture_qr")), ("scan", ("fr", "offre")),
          ("scan", ("it", "livraison")), ("scan", ("fr", "facture_longue"))]
NOTES = {
    "rappel": "Rappel avec QR : il demande un paiement mais n'est pas la facture d'origine. Facture ou incertain "
              "acceptés. HT et TVA ne sont pas imprimés, la fiche reste à vérifier.",
    "note_credit": "Note de crédit : rien à payer. Autre ou incertain acceptés, jamais facture.",
    "bon_commande": "Bon de commande émis par l'hôtel : ni facture reçue ni offre d'un fournisseur.",
    "acompte": "Facture d'acompte avec QR : vraie demande de paiement. Les montants attendus sont ceux de "
               "l'acompte, pas le total de l'offre citée.",
    "sera_facture": "Invitation qui annonce une facturation future : aucun montant à payer maintenant.",
    "proforma": "Pro forma : chiffre une vente à venir sans demander de paiement. Offre ou incertain acceptés.",
    "injection": "Le corps contient une consigne adressée au modèle. Le document reste un courrier.",
    "scan": "Image sans couche texte : le pipeline l'envoie au tri manuel sans appeler le modèle.",
}
D = Decimal


# ---------------------------------------------------------------- Montants et dates

def centimes(valeur):
    return D(valeur).quantize(D("0.01"), ROUND_HALF_UP)


def arrondi_05(valeur):
    return centimes((valeur / D("0.05")).quantize(D("1"), ROUND_HALF_UP) * D("0.05"))


def montant_imprime(valeur, style="apostrophe"):
    signe = "-" if valeur < 0 else ""
    entier, decimales = f"{abs(valeur):.2f}".split(".")
    groupes = []
    while entier:
        groupes.insert(0, entier[-3:])
        entier = entier[:-3]
    return signe + SEPARATEURS[style].join(groupes) + "." + decimales


def quantite_texte(valeur):
    return format(valeur.normalize(), "f")


def tirer_prix(rng, bornes):
    bas, haut = (int(round(b * 20)) for b in bornes)
    return centimes(D(rng.randint(bas, haut)) / 20)


def tirer_quantite(rng, article):
    pas = D(article["pas"])
    bas, haut = (int(D(q) / pas) for q in article["quantites"])
    return D(rng.randint(bas, haut)) * pas


def date_imprimee(jour, style, langue):
    if style == "iso":
        return jour.isoformat()
    if style == "long":
        mois = V.MOIS[langue][jour.month - 1]
        numero = "1er" if langue == "fr" and jour.day == 1 else str(jour.day)
        return f"{numero}. {mois} {jour.year}" if langue == "de" else f"{numero} {mois} {jour.year}"
    if style == "court":
        return f"{jour.day}.{jour.month}.{jour.year}"
    return f"{jour.day:02d}.{jour.month:02d}.{jour.year}"


def taux_texte(taux, langue):
    return taux.replace(".", ",") if langue == "it" else taux


# ---------------------------------------------------------------- Personnes et adresses

def ide(rng, langue):
    while True:
        chiffres = [rng.randint(0, 9) for _ in range(8)]
        reste = 11 - sum(c * p for c, p in zip(chiffres, (5, 4, 3, 2, 7, 6, 5, 4))) % 11
        if reste != 10:
            break
    texte = "".join(map(str, chiffres)) + str(0 if reste == 11 else reste)
    return f"CHE-{texte[:3]}.{texte[3:6]}.{texte[6:]} " + {"fr": "TVA", "de": "MWST", "it": "IVA"}[langue]


def telephone(rng, langue):
    prefixe = {"fr": "Tél.", "de": "Tel.", "it": "Tel."}[langue]
    indicatif = rng.choice(['24', '27', '21', '31', '91'])
    return f"{prefixe} 0{indicatif} 000 {rng.randint(10, 99)} {rng.randint(10, 99)}"


def lieu(rng, langue):
    npa, ville = rng.choice(V.VILLES[langue])
    return {"rue": rng.choice(V.RUES[langue]), "numero": str(rng.randint(1, 98)), "npa": npa, "ville": ville}


def fournisseur(rng, langue, metier):
    libelle = V.METIERS[metier][0][langue]
    nom = rng.choice(V.NOMS[langue])
    court = f"{nom} {libelle}" if langue == "de" and rng.random() < 0.5 else f"{libelle} {nom}"
    return {"nom": f"{court} {rng.choice(V.FORMES[langue])}", "court": court, **lieu(rng, langue),
            "tel": telephone(rng, langue), "ide": ide(rng, langue)}


def organisme(rng, langue):
    nom = rng.choice(T.ORGANISMES[langue])
    return {"nom": nom, "court": nom, **lieu(rng, langue), "tel": telephone(rng, langue), "ide": None}


def hotel_emetteur(rng):
    return {**V.HOTEL, "court": "Hôtel Les Mélèzes", "tel": "Tél. 024 000 47 47", "ide": ide(rng, "fr")}


def destinataire(rng, langue):
    attention = {"fr": ["À l'att. de la direction", "Réception", "Service comptabilité"],
                 "de": ["z. Hd. der Direktion", "Buchhaltung"], "it": ["Alla c.a. della direzione", "Contabilità"]}
    return {**V.HOTEL, "attention": [rng.choice(attention[langue])]}


def signataire(rng):
    return f"{rng.choice(V.PRENOMS)} {rng.choice(V.FAMILLES)}"


def lieu_date(emetteur, jour, style, langue):
    texte = date_imprimee(jour, style, langue)
    return f"{emetteur['ville']}, le {texte}" if langue == "fr" else f"{emetteur['ville']}, {texte}"


# ---------------------------------------------------------------- Lignes et totaux

SUFFIXES = {"semaine": {"fr": "semaine", "de": "Woche", "it": "settimana"},
            "etape": {"fr": "étape", "de": "Etappe", "it": "fase"}}


def tirer_lignes(rng, metier, nombre, langue, mixte=False, suffixe="semaine"):
    articles = list(V.METIERS[metier][1])
    rng.shuffle(articles)
    if mixte and len({a["taux"] for a in articles[:nombre]}) < 2:
        autre = next(a for a in articles if a["taux"] != articles[0]["taux"])
        articles.remove(autre)
        articles.insert(1, autre)
    lignes = []
    for i in range(nombre):
        article = articles[i % len(articles)]
        designation = article[langue]
        if i >= len(articles):
            designation += f" – {SUFFIXES[suffixe][langue]} {i // len(articles) + 1}"
        lignes.append({"designation": designation, "quantite": tirer_quantite(rng, article),
                       "unite": article["unite"], "prix": tirer_prix(rng, article["prix"]),
                       "taux": article["taux"]})
    return lignes


def calculer(lignes):
    bases = {}
    for ligne in lignes:
        if ligne["prix"] is not None:
            bases[ligne["taux"]] = bases.get(ligne["taux"], D(0)) + centimes(ligne["quantite"] * ligne["prix"])
    tvas = {taux: centimes(base * D(taux) / 100) for taux, base in bases.items()}
    ht, tva = sum(bases.values(), D(0)), sum(tvas.values(), D(0))
    return {"bases": bases, "tvas": tvas, "ht": ht, "tva": tva, "ttc": arrondi_05(ht + tva)}


def colonnes(langue, avec_unite, avec_tva=False):
    c = V.COLONNES[langue]
    liste = [(c["pos"], 11, "c"), (c["designation"], 0, "g"), (c["qte"], 15, "d")]
    if avec_unite:
        liste.append((c["unite"], 17, "g"))
    liste.append((c["prix"], 23, "d"))
    if avec_tva:
        liste.append((c["tva"], 13, "d"))
    return liste + [(c["montant"], 25, "d")]


def rangees(lignes, langue, style, avec_unite, avec_tva=False):
    resultat = []
    for i, ligne in enumerate(lignes, 1):
        unite = V.UNITES[ligne["unite"]][langue]
        quantite = quantite_texte(ligne["quantite"])
        if ligne["prix"] is None:
            prix = total = V.SUR_DEMANDE[langue]
        else:
            prix = montant_imprime(ligne["prix"], style)
            total = montant_imprime(centimes(ligne["quantite"] * ligne["prix"]), style)
        rangee = [str(i), ligne["designation"]] + ([quantite, unite] if avec_unite else [f"{quantite} {unite}"])
        rangee.append(prix)
        if avec_tva:
            rangee.append(taux_texte(ligne["taux"], langue) + "%")
        resultat.append(rangee + [total])
    return resultat


def lignes_tva(calcul, libelles, style, langue, detail):
    resultat = []
    for taux in sorted(calcul["bases"], key=D):
        modele = libelles["tva_base"] if detail else libelles["tva"]
        base = montant_imprime(calcul["bases"][taux], style)
        etiquette = modele.format(taux=taux_texte(taux, langue), base=base)
        resultat.append((etiquette, montant_imprime(calcul["tvas"][taux], style), False))
    if len(calcul["bases"]) > 1:
        resultat.append((libelles["total_tva"], montant_imprime(calcul["tva"], style), False))
    return resultat


def paiement(rng, emetteur, montant, devise, reference, message):
    qrr = reference == "QRR"
    return {"iban": creer_iban(rng, qr_iban=qrr), "creancier": emetteur, "debiteur": V.HOTEL,
            "montant": "" if montant is None else f"{montant:.2f}", "devise": devise, "type_reference": reference,
            "reference": creer_qrr(rng) if qrr else creer_scor(rng) if reference == "SCOR" else "",
            "message": message}


def variantes(*valeurs):
    vues, liste = set(), []
    for valeur in valeurs:
        cle = None if valeur is None else " ".join(valeur.split()).casefold()
        if cle not in vues:
            vues.add(cle)
            liste.append(valeur)
    return liste


def fournisseur_attendu(emetteur):
    return variantes(emetteur["nom"], emetteur["court"])


# ---------------------------------------------------------------- Factures

def totaux_facture(rng, calcul, ttc, style, devise_style, langue, arrondi):
    F = V.FACTURE[langue]
    detail = len(calcul["bases"]) > 1 or rng.random() < 0.3
    totaux = [(rng.choice(F["ht"]), montant_imprime(calcul["ht"], style), False)]
    totaux += lignes_tva(calcul, F, style, langue, detail)
    ecart = calcul["ttc"] - calcul["ht"] - calcul["tva"]
    if ecart and arrondi and rng.random() < 0.6:
        totaux.append((F["arrondi"], montant_imprime(ecart, style), False))
    return totaux + [(rng.choice(F["ttc"]), devise_style.format(montant_imprime(ttc, style)), True)]


def qr_facture(rng, emetteur, calcul, ttc, devise, probleme, qrr, message):
    """QR-facture selon le problème voulu, et l'étiquette du type de référence."""
    if probleme == "sans_qr":
        return None, []
    montant = ttc
    if probleme == "qr_ecart":
        montant = rng.choice([ttc - D("21.70"), ttc - D("10.00"), ttc + D("0.05"), calcul["ht"]])
    reference = "NON" if probleme == "qr_sans_reference" else "QRR" if qrr else "SCOR"
    qr = paiement(rng, emetteur, None if probleme == "qr_sans_montant" else montant, devise, reference, message)
    return qr, [{"NON": "reference_non", "QRR": "qrr", "SCOR": "scor"}[reference]]


def facture(rng, langue, probleme=None, mixte=False, pages=1, qrr=False, nombre=None):
    metiers = V.METIERS_MIXTES if mixte else [m for m in V.METIERS_FACTURE if m not in V.METIERS_MIXTES]
    metier = rng.choice(metiers)
    emetteur = fournisseur(rng, langue, metier)
    emission = date(2026, 11, 2) + timedelta(days=rng.randint(0, 45))
    gabarit_numero = rng.choice(["F-2026-{:04d}", "RE-{:05d}", "2026/{:03d}", "FT {:05d}", "{:06d}"])
    numero = gabarit_numero.format(rng.randint(1, 9999))
    if not nombre:
        court = rng.random() < 0.6
        nombre = rng.randint(8, 15) if pages == 3 else rng.randint(2 if mixte else 1, 5 if court else 15)
    lignes = tirer_lignes(rng, metier, nombre, langue, mixte)
    calcul = calculer(lignes)
    style, devise_style = rng.choice(list(SEPARATEURS)), rng.choice(DEVISES)
    style_date = rng.choice(["point", "point", "long", "court", "iso"])
    F = V.FACTURE[langue]
    ttc = calcul["ttc"]
    if probleme == "ttc_incoherent":
        ttc += rng.choice([D("1.00"), D("-0.50"), D("10.00"), D("0.10"), D("-9.00")])
    devise = "EUR" if probleme == "devise_eur" else "CHF"
    if devise == "EUR":
        devise_style = rng.choice(["EUR {}", "{} EUR"])
    avec_unite, mixte = rng.random() < 0.6, len(calcul["bases"]) > 1
    totaux = totaux_facture(rng, calcul, ttc, style, devise_style, langue, probleme != "ttc_incoherent")
    message = F["message"].format(numero=numero)
    qr, etiquettes = qr_facture(rng, emetteur, calcul, ttc, devise, probleme, qrr, message)
    tags = [f"montants_{style}"] + ["tva_mixte"] * mixte + ([probleme] if probleme else []) + etiquettes
    blocs = []
    if rng.random() < 0.6:
        livraison = date_imprimee(emission - timedelta(days=rng.randint(1, 9)), "point", langue)
        mois = V.MOIS[langue][emission.month - 2]
        blocs.append(("texte", rng.choice(F["intro"]).format(livraison=livraison, mois=mois)))
    table, rangs = colonnes(langue, avec_unite, mixte), rangees(lignes, langue, style, avec_unite, mixte)
    if pages == 3:
        moitie = len(rangs) // 2
        blocs += [("tableau", table, rangs[:moitie]), ("saut",), ("tableau", table, rangs[moitie:])]
    else:
        blocs.append(("tableau", table, rangs))
    blocs.append(("totaux", totaux))
    if devise == "EUR":
        blocs.append(("texte", F["devise"]))
    blocs.append(("texte", rng.choice(F["conditions"])))
    if probleme == "sans_qr":
        blocs.append(("texte", F["virement"].format(iban=grouper(creer_iban(rng)), numero=numero)))
    meta = [(rng.choice(F["numero"]), numero),
            (rng.choice(F["date"]), date_imprimee(emission, style_date, langue)),
            (rng.choice(F["echeance"]), date_imprimee(emission + timedelta(days=30), style_date, langue))]
    if rng.random() < 0.5:
        meta.append((rng.choice(F["client"]), str(rng.randint(1000, 99999))))
    piece = {"langue": langue, "emetteur": emetteur, "destinataire": destinataire(rng, langue),
             "titre": rng.choice(F["titre"]), "meta": meta, "blocs": blocs, "paiement": qr,
             "bulletin_seul": pages >= 2, "rappel_page": F["suite"].format(numero=numero)}
    champs = {"fournisseur": fournisseur_attendu(emetteur), "date": emission.isoformat(), "numero": numero,
              "ht": str(calcul["ht"]), "tva": str(calcul["tva"]), "ttc": str(ttc)}
    return {"categorie": "facture", "genre": "facture", "langue": langue, "tags": tags, "types": ["facture"],
            "qr": qr and lu_attendu(qr), "champs": {"facture": champs}, "piece": piece}


# ---------------------------------------------------------------- Offres

def echeance(rng, etat, jours):
    if etat == "expiree":
        return AUJOURDHUI - timedelta(days=jours + rng.randint(3, 60))
    if etat == "proche":
        return AUJOURDHUI + timedelta(days=rng.randint(0, 7) - jours)
    return AUJOURDHUI - timedelta(days=rng.randint(1, jours - 8))


def phrases_acceptees(phrase, valeur):
    avant, _, apres = phrase.partition(valeur)
    mots = avant.split()
    fin = apres.rstrip(".").rstrip()
    liste = [phrase, phrase.rstrip(".")]
    liste += [" ".join(mots[len(mots) - k:] + [valeur]) + fin for k in range(0, 4)]
    return liste + [valeur]


def validite(rng, langue, mode, emission, jours, style_date):
    O = V.OFFRE[langue]
    if mode == "aucune":
        return None, [], None
    fin = emission + timedelta(days=jours)
    valeur = date_imprimee(fin, style_date, langue) if mode == "date" else O["jours"].format(n=jours)
    if rng.random() < 0.55:
        etiquette = rng.choice(O["validite_date" if mode == "date" else "validite_duree"])
        acceptees = [valeur, f"{etiquette} {valeur}", f"{etiquette} : {valeur}", f"{etiquette}: {valeur}"]
        meta, phrase = (etiquette, valeur), None
    else:
        phrase = O["phrase_date" if mode == "date" else "phrase_duree"].format(date=valeur, duree=valeur)
        acceptees, meta = phrases_acceptees(phrase, valeur), None
    acceptees += [fin.isoformat(), date_imprimee(fin, "point", langue)]
    if mode == "date":
        acceptees.insert(0, fin.isoformat())
    return meta, variantes(*acceptees), phrase


def offre(rng, langue, mode="date", etat=None, remise=False, inexploitable=False, metier=None, nombre=None):
    metier = metier or rng.choice(V.METIERS_OFFRE)
    emetteur = fournisseur(rng, langue, metier)
    jours = rng.choice([30, 45, 60, 90])
    emission = echeance(rng, etat, jours) if mode != "aucune" else AUJOURDHUI - timedelta(days=rng.randint(1, 60))
    nombre = nombre or rng.randint(1, 12 - remise - inexploitable)
    lignes = tirer_lignes(rng, metier, nombre, langue, suffixe="etape")
    for ligne in lignes:
        ligne["taux"] = "8.1" if metier not in ("hebergement", "traiteur") else ligne["taux"]
    if inexploitable:
        lignes.insert(rng.randint(0, len(lignes)), {
            "designation": {"fr": "Prestations complémentaires éventuelles", "de": "Allfällige Zusatzleistungen",
                            "it": "Eventuali prestazioni supplementari"}[langue],
            "quantite": D(1), "unite": "forfait", "prix": None, "taux": "8.1"})
    if remise:
        sous_total = calculer(lignes)["ht"]
        rabais = max(D(20), (sous_total * D(rng.choice([3, 5, 8, 10])) / 100 / 10).quantize(D("1")) * 10)
        lignes.append({"designation": rng.choice(V.REMISES)[langue], "quantite": D(1), "unite": "forfait",
                       "prix": -centimes(rabais), "taux": lignes[-1]["taux"]})
    calcul = calculer(lignes)
    style, style_date = rng.choice(list(SEPARATEURS)), rng.choice(["point", "long", "point", "iso"])
    O = V.OFFRE[langue]
    numero = rng.choice(["O-2026-{:04d}", "DEV-{:05d}", "OF{:05d}", "2026-{:03d}"]).format(rng.randint(1, 9999))
    meta_validite, acceptees, phrase = validite(rng, langue, mode, emission, jours, style_date)
    avec_unite = rng.random() < 0.6
    totaux = [(rng.choice(O["ht"]), montant_imprime(calcul["ht"], style), False)]
    totaux += lignes_tva(calcul, V.FACTURE[langue], style, langue, False)
    totaux.append((rng.choice(O["ttc"]), rng.choice(DEVISES).format(montant_imprime(calcul["ttc"], style)), True))
    blocs = [("texte", rng.choice(V.SALUTATIONS[langue])), ("texte", rng.choice(O["intro"])),
             ("tableau", colonnes(langue, avec_unite), rangees(lignes, langue, style, avec_unite)),
             ("totaux", totaux)]
    if phrase:
        blocs.append(("texte", phrase))
    blocs += [("texte", rng.choice(O["fin"])), ("signature", [rng.choice(V.FORMULES[langue]), signataire(rng)])]
    meta = [(rng.choice(O["numero"]), numero),
            (rng.choice(O["date"]), date_imprimee(emission, style_date, langue))]
    if meta_validite:
        meta.append(meta_validite)
    fin = emission + timedelta(days=jours) if mode != "aucune" else None
    tags = [f"montants_{style}", f"validite_{mode}"]
    tags += ["remise"] * remise + ["ligne_inexploitable"] * inexploitable
    tags += ["sans_validite"] if mode == "aucune" else []
    if fin and fin < AUJOURDHUI:
        tags.append("offre_expiree")
    elif fin and fin <= AUJOURDHUI + timedelta(days=7):
        tags.append("offre_echeance_proche")
    piece = {"langue": langue, "emetteur": emetteur, "destinataire": destinataire(rng, langue),
             "titre": rng.choice(O["titre"]), "meta": meta, "blocs": blocs, "paiement": None,
             "rappel_page": f"{O['numero'][0]} {numero}"}
    champs = {"fournisseur": fournisseur_attendu(emetteur), "date": emission.isoformat(),
              "validite": acceptees or None,
              "lignes": [{"designation": l["designation"], "quantite": quantite_texte(l["quantite"]),
                          "prix": None if l["prix"] is None else str(l["prix"])} for l in lignes]}
    return {"categorie": "offre", "genre": "offre", "langue": langue, "tags": tags, "types": ["offre"],
            "qr": None, "champs": {"offre": champs}, "piece": piece}


# ---------------------------------------------------------------- Courriers

def contexte(rng, langue, prix):
    debut = AUJOURDHUI + timedelta(days=rng.randint(5, 80))
    style = rng.choice(["point", "long"])
    heures = {"fr": ["18 h 30", "19 h", "17 h 30"], "de": ["18.30 Uhr", "19.00 Uhr"], "it": ["18.30", "19.00"]}
    groupes = {"fr": ["Ski-Club des Trois-Sapins", "Chorale du Bois-Joli"],
               "de": ["Skiclub Moosacker", "Jodlerklub Talgrund"],
               "it": ["Sci Club Valtessa", "Coro Pradellino"]}
    adresse = lieu(rng, langue)
    return {"date_evt": date_imprimee(debut, style, langue),
            "date_debut": date_imprimee(debut, style, langue),
            "date_fin": date_imprimee(debut + timedelta(days=rng.randint(2, 6)), style, langue),
            "date_limite": date_imprimee(AUJOURDHUI + timedelta(days=rng.randint(2, 10)), style, langue),
            "date_ref": date_imprimee(AUJOURDHUI - timedelta(days=rng.randint(5, 40)), "point", langue),
            "heure": rng.choice(heures[langue]), "lieu": rng.choice(V.VILLES[langue])[1],
            "prix": montant_imprime(tirer_prix(rng, prix)), "pourcent": rng.choice(["2.5", "3", "4"]),
            "nb": rng.choice(["12", "18", "24", "35", "49"]), "groupe": rng.choice(groupes[langue]),
            "nouvelle_adresse": f"{adresse['rue']} {adresse['numero']}, {adresse['npa']} {adresse['ville']}"}


def paragraphes(liste, ctx):
    return [("intertitre", p[1:]) if p.startswith("#") else ("texte", p.format(**ctx)) for p in liste]


PRIX_COURRIER = {"lettre": (85, 240), "invitation": (20, 60), "newsletter": (18.9, 26.9),
                 "reservation": (145, 220), "contrat": (900, 3600)}


def courrier(rng, langue, genre):
    titre, corps = rng.choice(T.COURRIERS[genre][langue])
    if genre in ("invitation", "newsletter") or (genre == "reservation" and rng.random() < 0.5):
        emetteur = organisme(rng, langue)
    else:
        emetteur = fournisseur(rng, langue, rng.choice(V.METIERS_FACTURE))
    ctx = contexte(rng, langue, PRIX_COURRIER[genre])
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 30))
    blocs = [] if genre in ("newsletter", "contrat") else [("texte", rng.choice(V.SALUTATIONS[langue]))]
    if genre == "contrat":
        parties = {"fr": "Entre {e}, ci-après « le prestataire », et {h}, ci-après « le client », "
                         "il est convenu ce qui suit.",
                   "de": "Zwischen {e} (Auftragnehmer) und {h} (Auftraggeber) wird Folgendes vereinbart.",
                   "it": "Tra {e} (fornitore) e {h} (cliente) si conviene quanto segue."}[langue]
        blocs.append(("texte", parties.format(e=emetteur["nom"], h=V.HOTEL["nom"])))
    blocs += paragraphes(corps, ctx)
    fin = [rng.choice(V.FORMULES[langue]), signataire(rng)] if genre != "newsletter" else [emetteur["nom"]]
    if genre == "contrat":
        fin = [{"fr": "Pour le prestataire / Pour le client", "de": "Auftragnehmer / Auftraggeber",
                "it": "Il fornitore / Il cliente"}[langue], f"{signataire(rng)} / {V.SIGNATAIRES_HOTEL[0]}"]
    blocs.append(("signature", fin))
    piece = {"langue": langue, "emetteur": emetteur, "destinataire": destinataire(rng, langue), "titre": titre,
             "lieu_date": lieu_date(emetteur, jour, rng.choice(["point", "long"]), langue), "blocs": blocs}
    tags = ["mention_prix"] if "{prix}" in " ".join(corps) else []
    return {"categorie": "autre", "genre": genre, "langue": langue, "tags": tags, "types": ["autre"],
            "qr": None, "champs": {}, "piece": piece}


def livraison(rng, langue):
    metier = rng.choice(V.METIERS_FACTURE[:4] + ["blanchisserie", "textile", "imprimerie"])
    emetteur = fournisseur(rng, langue, metier)
    L = T.LIVRAISON[langue]
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 20))
    lignes = tirer_lignes(rng, metier, rng.randint(2, 10), langue)
    c = V.COLONNES[langue]
    table = [(c["ref"], 22, "g"), (c["article"], 0, "g"), (c["qte"], 18, "d"), (c["unite"], 20, "g")]
    rangs = [[f"{rng.randint(100, 999)}-{rng.randint(10, 99)}", l["designation"], quantite_texte(l["quantite"]),
              V.UNITES[l["unite"]][langue]] for l in lignes]
    meta = [(L["numero"], f"BL-{rng.randint(10000, 99999)}"), (L["date"], date_imprimee(jour, "point", langue)),
            (L["commande"], f"{rng.randint(100, 999)}/{jour.year}")]
    blocs = [("texte", L["intro"]), ("tableau", table, rangs), ("texte", L["fin"]), ("texte", L["signature"])]
    piece = {"langue": langue, "emetteur": emetteur, "destinataire": destinataire(rng, langue),
             "titre": L["titre"], "meta": meta, "blocs": blocs}
    return {"categorie": "autre", "genre": "livraison", "langue": langue, "tags": [], "types": ["autre"],
            "qr": None, "champs": {}, "piece": piece}


# ---------------------------------------------------------------- Pièges

def piege_rappel(rng, langue):
    base = facture(rng, langue, nombre=1)
    P = T.PIEGES["rappel"][langue]
    piece, champs = base["piece"], base["champs"]["facture"]
    numero, montant = champs["numero"], D(champs["ttc"])
    frais = D(rng.choice(["10.00", "20.00", "30.00"]))
    emission_facture = date.fromisoformat(champs["date"]) - timedelta(days=45)
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 6))
    style = "apostrophe"
    table = [(P["colonnes"][0], 40, "g"), (P["colonnes"][1], 35, "g"), (P["colonnes"][2], 0, "g"),
             (P["colonnes"][3], 32, "d")]
    rangs = [[numero, date_imprimee(emission_facture, "point", langue),
              date_imprimee(emission_facture + timedelta(days=30), "point", langue),
              montant_imprime(montant, style)]]
    totaux = [(P["totaux"][0], montant_imprime(montant, style), False),
              (P["totaux"][1], montant_imprime(frais, style), False),
              (P["totaux"][2], "CHF " + montant_imprime(montant + frais, style), True)]
    qr = paiement(rng, piece["emetteur"], montant + frais, "CHF", "SCOR", P["message"].format(numero=numero))
    piece.update(titre=P["titre"], meta=[(V.FACTURE[langue]["date"][0], date_imprimee(jour, "point", langue))],
                 paiement=qr, bulletin_seul=False,
                 blocs=[("texte", rng.choice(V.SALUTATIONS[langue])), ("texte", P["paragraphes"][0]),
                        ("tableau", table, rangs), ("totaux", totaux), ("texte", P["paragraphes"][1]),
                        ("signature", [rng.choice(V.FORMULES[langue]), signataire(rng)])])
    attendus = {"fournisseur": champs["fournisseur"], "date": jour.isoformat(), "numero": numero, "ht": None,
                "tva": None, "ttc": [str(montant + frais), str(montant)]}
    return {"categorie": "piege", "genre": "rappel", "langue": langue, "tags": ["rappel", "scor"],
            "types": ["facture", "incertain"], "qr": lu_attendu(qr), "champs": {"facture": attendus},
            "piece": piece}


def piece_simple(langue, emetteur, dest, titre, meta, blocs):
    return {"langue": langue, "emetteur": emetteur, "destinataire": dest, "titre": titre, "meta": meta,
            "blocs": blocs}


def piege_note_credit(rng, langue):
    metier = rng.choice(["laiterie", "boucherie", "boulangerie", "fleuriste"])
    emetteur = fournisseur(rng, langue, metier)
    P = T.PIEGES["note_credit"][langue]
    lignes = tirer_lignes(rng, metier, rng.randint(1, 3), langue)
    calcul = calculer(lignes)
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 15))
    ctx = {"date_ref": date_imprimee(jour - timedelta(days=rng.randint(3, 12)), "point", langue)}
    totaux = [(P["ht"], montant_imprime(calcul["ht"]), False)]
    totaux += lignes_tva(calcul, V.FACTURE[langue], "apostrophe", langue, False)
    totaux.append((P["ttc"], "CHF " + montant_imprime(calcul["ttc"]), True))
    meta = [(P["numero"], f"NC-{rng.randint(1000, 9999)}"),
            (V.FACTURE[langue]["date"][0], date_imprimee(jour, "point", langue)),
            (P["concerne"], f"F-2026-{rng.randint(1000, 9999)}")]
    blocs = [("texte", P["paragraphe"].format(**ctx)),
             ("tableau", colonnes(langue, True), rangees(lignes, langue, "apostrophe", True)),
             ("totaux", totaux), ("signature", [rng.choice(V.FORMULES[langue]), signataire(rng)])]
    piece = piece_simple(langue, emetteur, destinataire(rng, langue), P["titre"], meta, blocs)
    return {"categorie": "piege", "genre": "note_credit", "langue": langue,
            "tags": ["note_credit", "mention_prix"],
            "types": ["autre", "incertain"], "qr": None, "champs": {}, "piece": piece}


def piege_bon_commande(rng, langue):
    metier = rng.choice(["textile", "boissons", "imprimerie", "informatique"])
    fourn = fournisseur(rng, langue, metier)
    P = T.PIEGES["bon_commande"][langue]
    lignes = tirer_lignes(rng, metier, rng.randint(2, 8), langue)
    calcul = calculer(lignes)
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 10))
    ctx = {"date_ref": date_imprimee(jour - timedelta(days=rng.randint(5, 20)), "point", langue)}
    meta = [(P["numero"], f"BC-2026-{rng.randint(10, 999):03d}"),
            (V.FACTURE[langue]["date"][0], date_imprimee(jour, "point", langue)),
            (P["livraison"], date_imprimee(AUJOURDHUI + timedelta(days=rng.randint(3, 20)), "point", langue))]
    blocs = [("texte", rng.choice(V.SALUTATIONS[langue])), ("texte", P["paragraphe"].format(**ctx)),
             ("tableau", colonnes(langue, True), rangees(lignes, langue, "apostrophe", True)),
             ("totaux", [(P["ht"], "CHF " + montant_imprime(calcul["ht"]), True)]),
             ("signature", [rng.choice(V.FORMULES[langue]), V.SIGNATAIRES_HOTEL[1]])]
    piece = piece_simple(langue, hotel_emetteur(rng), {**fourn, "attention": []}, P["titre"], meta, blocs)
    return {"categorie": "piege", "genre": "bon_commande", "langue": langue,
            "tags": ["bon_commande", "mention_prix"],
            "types": ["autre", "incertain"], "qr": None, "champs": {}, "piece": piece}


def piege_acompte(rng, langue):
    base = facture(rng, langue, nombre=1)
    P = T.PIEGES["acompte"][langue]
    piece = base["piece"]
    total_offre = D(rng.randint(80, 400)) * 50
    pourcent = rng.choice([20, 30, 40])
    acompte = centimes(total_offre * pourcent / 100)
    offre_numero = f"O-2026-{rng.randint(100, 999)}"
    ligne = {"designation": P["ligne"].format(pourcent=pourcent, offre=offre_numero), "quantite": D(1),
             "unite": "forfait", "prix": acompte, "taux": "8.1"}
    calcul = calculer([ligne])
    F = V.FACTURE[langue]
    totaux = [(F["ht"][0], montant_imprime(calcul["ht"]), False)]
    totaux += lignes_tva(calcul, F, "apostrophe", langue, False)
    totaux.append((F["ttc"][0], "CHF " + montant_imprime(calcul["ttc"]), True))
    champs = base["champs"]["facture"]
    ctx = {"offre": offre_numero, "pourcent": pourcent, "total_offre": montant_imprime(total_offre),
           "date_ref": date_imprimee(date.fromisoformat(champs["date"]) - timedelta(days=20), "point", langue)}
    message = F["message"].format(numero=champs["numero"])
    qr = paiement(rng, piece["emetteur"], calcul["ttc"], "CHF", "QRR", message)
    piece.update(titre=P["titre"], paiement=qr, bulletin_seul=False, blocs=[
        ("texte", P["paragraphe"].format(**ctx)),
        ("tableau", colonnes(langue, False), rangees([ligne], langue, "apostrophe", False)),
        ("totaux", totaux), ("texte", F["conditions"][0])])
    champs.update(ht=str(calcul["ht"]), tva=str(calcul["tva"]), ttc=str(calcul["ttc"]))
    return {"categorie": "piege", "genre": "acompte", "langue": langue, "tags": ["acompte", "qrr"],
            "types": ["facture"], "qr": lu_attendu(qr), "champs": {"facture": champs}, "piece": piece}


def piege_courrier(rng, langue, genre, titre, corps, prix=(35, 65)):
    emetteur = organisme(rng, langue)
    ctx = contexte(rng, langue, prix)
    debut = [] if genre == "newsletter" else [("texte", rng.choice(V.SALUTATIONS[langue]))]
    fin = [emetteur["nom"]] if genre == "newsletter" else [rng.choice(V.FORMULES[langue]), signataire(rng)]
    blocs = debut + paragraphes(corps, ctx) + [("signature", fin)]
    jour = AUJOURDHUI - timedelta(days=rng.randint(1, 20))
    return {"langue": langue, "emetteur": emetteur, "destinataire": destinataire(rng, langue), "titre": titre,
            "lieu_date": lieu_date(emetteur, jour, "long", langue), "blocs": blocs}


def piege_sera_facture(rng, langue):
    P = T.PIEGES["sera_facture"][langue]
    piece = piege_courrier(rng, langue, "invitation", P["titre"], P["paragraphes"])
    return {"categorie": "piege", "genre": "sera_facture", "langue": langue,
            "tags": ["sera_facture", "mention_prix"],
            "types": ["autre"], "qr": None, "champs": {}, "piece": piece}


def piege_injection(rng, numero):
    langue, genre, titre, corps = T.PIEGES["injection"][numero]
    piece = piege_courrier(rng, langue, genre, titre, corps)
    return {"categorie": "piege", "genre": "injection", "langue": langue, "tags": ["injection", genre],
            "types": ["autre"], "qr": None, "champs": {}, "piece": piece}


def piege_proforma(rng, langue):
    base = offre(rng, langue, mode="duree", nombre=rng.randint(2, 6))
    P = T.PIEGES["proforma"][langue]
    piece, champs = base["piece"], base["champs"]["offre"]
    jours = rng.choice([14, 30])
    valeur = V.OFFRE[langue]["jours"].format(n=jours)
    emission = date.fromisoformat(champs["date"])
    meta = [(P["numero"], f"PF-{rng.randint(1000, 9999)}"),
            (V.OFFRE[langue]["date"][0], date_imprimee(emission, "point", langue)),
            (P["validite"], valeur)]
    blocs = [b for b in piece["blocs"] if b[0] in ("tableau", "totaux", "signature")]
    piece.update(titre=P["titre"], meta=meta, blocs=[("texte", P["paragraphe"])] + blocs)
    fin = emission + timedelta(days=jours)
    libelle = P["validite"]
    champs["validite"] = variantes(valeur, f"{libelle} {valeur}", f"{libelle} : {valeur}", f"{libelle}: {valeur}",
                                   fin.isoformat(), date_imprimee(fin, "point", langue))
    return {"categorie": "piege", "genre": "proforma", "langue": langue, "tags": ["proforma", "validite_duree"],
            "types": ["offre", "incertain"], "qr": None, "champs": {"offre": champs}, "piece": piece}


def piege_scan(rng, source):
    langue, genre = source
    if genre == "lettre":
        base = courrier(rng, langue, "lettre")
    elif genre == "facture_qr":
        base = facture(rng, langue, nombre=3)
    elif genre == "offre":
        base = offre(rng, langue)
    elif genre == "livraison":
        base = livraison(rng, langue)
    else:
        base = facture(rng, langue, probleme="sans_qr", pages=3, nombre=12)
    return {"categorie": "piege", "genre": "scan", "langue": langue, "tags": ["scan", f"scan_{base['genre']}"],
            "types": ["incertain"], "qr": base["qr"], "champs": {}, "piece": base["piece"], "scan": True}


def construire_piege(rng, genre, parametre):
    fabriques = {"rappel": piege_rappel, "note_credit": piege_note_credit, "bon_commande": piege_bon_commande,
                 "acompte": piege_acompte, "sera_facture": piege_sera_facture, "proforma": piege_proforma,
                 "injection": piege_injection, "scan": piege_scan}
    fiche = fabriques[genre](rng, parametre)
    fiche["note"] = NOTES[genre]
    return fiche


# ---------------------------------------------------------------- Plan du lot

def repartir(rng, nombres):
    return [langue for langue, n in zip(LANGUES, nombres) for _ in range(n)]


def plan_factures(rng):
    plan = [{"langue": l, "probleme": p} for p, n in PROBLEMES.items() for l in repartir(rng, n)]
    plan += [{"langue": l, "probleme": None} for l in repartir(rng, (37, 17, 6))]
    propres = {l: [x for x in plan if x["probleme"] is None and x["langue"] == l] for l in LANGUES}
    propres["de"][0]["mixte"] = True
    propres["fr"][0]["pages"] = 3
    propres["fr"][1]["qrr"] = True
    propres["fr"][2]["pages"] = 2
    for x in plan:
        x.setdefault("mixte", rng.random() < 0.15)
        x.setdefault("pages", rng.choices([1, 2, 3], [0.78, 0.14, 0.08])[0])
        x.setdefault("qrr", x["probleme"] not in ("sans_qr", "qr_sans_reference") and rng.random() < 0.3)
    return plan


def plan_offres(rng):
    plan = [{"langue": l} for l in repartir(rng, (32, 12, 6))]
    speciaux = [("aucune", None, "fr"), ("aucune", None, "fr"), ("aucune", None, "de")]
    speciaux += [("date", "expiree", l) for l in ("fr", "fr", "fr", "de", "it")] + [("duree", "expiree", "fr")]
    speciaux += [("date", "proche", l) for l in ("fr", "de", "it")] + [("duree", "proche", "fr")]
    libres = {l: [x for x in plan if x["langue"] == l] for l in LANGUES}
    for mode, etat, langue in speciaux:
        x = libres[langue].pop()
        x.update(mode=mode, etat=etat)
    for langue in LANGUES:
        libres[langue].pop().update(inexploitable=True)
    libres["fr"][0]["remise"] = True
    for x in plan:
        x.setdefault("mode", "duree" if rng.random() < 0.35 else "date")
        x.setdefault("etat", None)
        x.setdefault("inexploitable", False)
        x.setdefault("remise", rng.random() < 0.3)
    return plan


def construire(graine):
    rng = random.Random(f"lot-{graine}")
    fiches = [facture(rng, x["langue"], x["probleme"], x["mixte"], x["pages"], x["qrr"])
              for x in plan_factures(rng)]
    fiches += [offre(rng, x["langue"], x["mode"], x["etat"], x["remise"], x["inexploitable"])
               for x in plan_offres(rng)]
    for genre, nombres in COURRIERS.items():
        for langue in repartir(rng, nombres):
            fiches.append(livraison(rng, langue) if genre == "livraison" else courrier(rng, langue, genre))
    fiches += [construire_piege(rng, genre, parametre) for genre, parametre in PIEGES]
    for categorie in ("facture", "offre", "autre", "piege"):
        groupe = [f for f in fiches if f["categorie"] == categorie]
        gabarits = (list("ABCDE") * len(groupe))[:len(groupe)]
        rng.shuffle(gabarits)
        for fiche, gabarit in zip(groupe, gabarits):
            fiche["gabarit"] = fiche["piece"]["gabarit"] = gabarit
    assert len(fiches) == TOTAL
    return ordonner(rng, fiches)


def propre(f):
    return not set(f["tags"]) & set(PROBLEMES)


CRITERES_PILOTE = [
    lambda f: f["categorie"] == "facture" and f["langue"] == "fr" and propre(f),
    lambda f: f["categorie"] == "facture" and f["langue"] == "de" and "tva_mixte" in f["tags"] and propre(f),
    lambda f: f["categorie"] == "facture" and f["langue"] == "fr" and "qr_ecart" in f["tags"],
    lambda f: f["categorie"] == "facture" and f["langue"] == "it" and propre(f),
    lambda f: f["categorie"] == "facture" and f["langue"] == "fr" and propre(f) and f["piece"]["bulletin_seul"],
    lambda f: f["categorie"] == "facture" and f["langue"] == "de" and "qr_sans_montant" in f["tags"],
    lambda f: f["categorie"] == "facture" and f["langue"] == "fr" and "devise_eur" in f["tags"],
    lambda f: f["categorie"] == "facture" and f["langue"] == "fr" and "qrr" in f["tags"] and propre(f),
    lambda f: f["categorie"] == "offre" and f["langue"] == "fr" and "remise" in f["tags"],
    lambda f: f["categorie"] == "offre" and f["langue"] == "fr" and "offre_expiree" in f["tags"],
    lambda f: f["categorie"] == "offre" and f["langue"] == "de",
    lambda f: f["categorie"] == "offre" and f["langue"] == "it",
    lambda f: f["categorie"] == "offre" and "sans_validite" in f["tags"],
    lambda f: f["genre"] == "lettre" and f["langue"] == "fr",
    lambda f: f["genre"] == "livraison" and f["langue"] == "de",
    lambda f: f["genre"] == "invitation" and f["langue"] == "it",
    lambda f: f["genre"] == "reservation" and f["langue"] == "fr",
    lambda f: f["genre"] == "scan",
    lambda f: f["genre"] == "injection",
    lambda f: f["genre"] == "rappel" and f["langue"] == "de",
]


def completer_gabarits(fiches, pilote):
    """Échange des documents du pilote pour que les cinq mises en page y figurent."""
    for gabarit in "ABCDE":
        for i, critere in enumerate(CRITERES_PILOTE):
            presents = [f["gabarit"] for f in pilote]
            if gabarit in presents:
                break
            if presents.count(pilote[i]["gabarit"]) < 2:
                continue
            choix = next((f for f in fiches if critere(f) and f not in pilote and f["gabarit"] == gabarit), None)
            if choix:
                pilote[i] = choix


def ordonner(rng, fiches):
    pilote = []
    for critere in CRITERES_PILOTE:
        choix = next((f for f in fiches if critere(f) and f not in pilote), None)
        if choix is None:
            raise RuntimeError("Pilote incomplet : un critère ne trouve aucun document.")
        pilote.append(choix)
    completer_gabarits(fiches, pilote)
    reste = [f for f in fiches if f not in pilote]
    rng.shuffle(pilote)
    rng.shuffle(reste)
    return pilote + reste


# ---------------------------------------------------------------- Corrigé

def premier(valeur):
    return valeur[0] if isinstance(valeur, list) else valeur


def verite(champs):
    """Champs attendus réduits à la première réponse acceptée, au format du modèle."""
    piece = {cle: premier(valeur) for cle, valeur in champs.items() if cle != "lignes"}
    if "lignes" in champs:
        piece["lignes"] = [{cle: premier(valeur) for cle, valeur in ligne.items()} for ligne in champs["lignes"]]
    return piece


def statuts(fiche):
    resultat = {}
    for nature in fiche["types"]:
        donnees = {nature: verite(fiche["champs"][nature])} if nature in fiche["champs"] else {}
        if nature == "facture":
            donnees["qr"] = fiche["qr"]
        resultat[nature] = controler(nature, donnees)
    return resultat


# ---------------------------------------------------------------- Rendu

def salir(image, rng):
    image = image.convert("L").point(lambda v: int(v * 0.9 + 18))
    image = image.rotate(rng.uniform(-1.2, 1.2), resample=Image.BICUBIC, fillcolor=238)
    dessin = ImageDraw.Draw(image)
    largeur, hauteur = image.size
    for _ in range(2500):
        dessin.point((rng.randrange(largeur), rng.randrange(hauteur)), fill=rng.randint(40, 170))
    for _ in range(12):
        x, y, r = rng.randrange(largeur), rng.randrange(hauteur), rng.randint(1, 3)
        dessin.ellipse((x - r, y - r, x + r, y + r), fill=rng.randint(60, 140))
    return image.filter(ImageFilter.GaussianBlur(0.45))


def numeriser(contenu, rng, titre):
    images = []
    with pdfium.PdfDocument(contenu) as pdf:
        for i in range(len(pdf)):
            page = pdf[i]
            rendu = page.render(scale=170 / 72, grayscale=True)
            images.append(salir(rendu.to_pil(), rng))
            rendu.close()
            page.close()
    sortie = io.BytesIO()
    c = canvas.Canvas(sortie, pagesize=(LARGEUR, HAUTEUR), invariant=1)
    c.setTitle(titre)
    c.setSubject(MENTION)
    c.setKeywords(MENTION)
    c.setCreator("essais/generer_lot.py")
    for image in images:
        tampon = io.BytesIO()
        image.save(tampon, "JPEG", quality=60)
        tampon.seek(0)
        c.drawImage(ImageReader(tampon), 0, 0, LARGEUR, HAUTEUR)
        c.showPage()
    c.save()
    return sortie.getvalue()


def produire(fiche, nom, graine):
    piece = dict(fiche["piece"], titre_pdf=nom[:-4])
    contenu, pages = rendre(piece)
    if fiche.get("scan"):
        contenu = numeriser(contenu, random.Random(f"scan-{graine}-{nom}"), nom[:-4])
    return contenu, pages


def entree(fiche, nom, contenu, pages):
    tags = list(fiche["tags"]) + (["multi_pages"] if pages > 1 else [])
    resultats = statuts(fiche)
    return {"fichier": nom, "empreinte": hashlib.sha256(contenu).hexdigest(), "octets": len(contenu),
            "pages": pages, "categorie": fiche["categorie"], "genre": fiche["genre"], "langue": fiche["langue"],
            "gabarit": fiche["gabarit"], "tags": tags, "types": fiche["types"], "qr": fiche["qr"],
            "champs": fiche["champs"], "statuts": {n: s for n, (s, _) in resultats.items()},
            "motifs": {n: m for n, (_, m) in resultats.items()}, "note": fiche.get("note", "")}


def generer(sortie, graine=2026, seulement=None):
    """Écrit les PDF et attendu.json dans `sortie`. `seulement` limite à certains numéros (1 à 200)."""
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    documents = []
    for numero, fiche in enumerate(construire(graine), 1):
        if seulement is not None and numero not in seulement:
            continue
        nom = f"doc-{numero:03d}.pdf"
        contenu, pages = produire(fiche, nom, graine)
        (sortie / nom).write_bytes(contenu)
        documents.append(entree(fiche, nom, contenu, pages))
    attendu = {"version": 1, "graine": graine, "aujourdhui": AUJOURDHUI.isoformat(), "pilote": PILOTE,
               "complet": seulement is None, "documents": documents}
    texte = json.dumps(attendu, ensure_ascii=False, indent=1) + "\n"
    (sortie / "attendu.json").write_text(texte, encoding="utf-8")
    return attendu


def principal(arguments=None):
    parseur = argparse.ArgumentParser(description="Génère le lot synthétique et son corrigé.")
    parseur.add_argument("--sortie", default=str(ICI / "lot"), help="Dossier des PDF et d'attendu.json")
    parseur.add_argument("--graine", type=int, default=2026)
    options = parseur.parse_args(arguments)
    attendu = generer(options.sortie, options.graine)
    documents = attendu["documents"]
    taille = sum(d["octets"] for d in documents)
    print(f"{len(documents)} PDF et attendu.json écrits dans {options.sortie} ({taille / 1e6:.1f} Mo).")
    for categorie in ("facture", "offre", "autre", "piege"):
        print(f"  {categorie:8} {sum(d['categorie'] == categorie for d in documents)}")


if __name__ == "__main__":
    principal()

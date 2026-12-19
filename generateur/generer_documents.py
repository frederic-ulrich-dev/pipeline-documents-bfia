"""Génère des PDF fictifs (factures avec QR-facture, offres, courrier) pour
l'exercice « Le pipeline de documents » (BFIA, module 2).

Tout est inventé : fournisseurs, IBAN, références, montants.

Usage :  python generateur/generer_documents.py
Sortie : documents/individuels/*.pdf, documents/lots/*.pdf,
         documents/reponses.json (les bonnes réponses, pour les tests).
"""

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import segno
from reportlab.lib.colors import black, white, HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "documents"
LARGEUR, HAUTEUR = A4
GRIS = HexColor("#666666")

HOTEL = {
    "nom": "Hôtel Les Mélèzes SA",
    "rue": "Rue du Village", "no": "41",
    "npa": "1874", "ville": "Champéry", "pays": "CH",
}

MENTION = "Document fictif créé pour l'exercice BFIA. Aucune valeur commerciale."


# --------------------------------------------------------------------------
# Calculs : IBAN, références, montants
# --------------------------------------------------------------------------

def _mod97(chaine):
    nombre = "".join(str(int(ch, 36)) for ch in chaine)
    return int(nombre) % 97


def iban_ch(iid, compte):
    """IBAN suisse valide (clé de contrôle calculée) : IID 5 chiffres + compte 12."""
    bban = f"{iid}{compte:0>12}"
    cle = 98 - _mod97(bban + "CH00")
    return f"CH{cle:02d}{bban}"


def reference_qrr(base):
    """Référence QR (27 chiffres) avec chiffre de contrôle modulo 10 récursif."""
    base = f"{base:0>26}"
    table = [0, 9, 4, 6, 8, 2, 7, 1, 3, 5]
    report = 0
    for chiffre in base:
        report = table[(report + int(chiffre)) % 10]
    return base + str((10 - report) % 10)


def reference_scor(base):
    """Référence créancier ISO 11649 (RF..)."""
    cle = 98 - _mod97(base + "RF00")
    return f"RF{cle:02d}{base}"


def chf(valeur):
    return Decimal(valeur).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def arrondi_5ct(valeur):
    return (Decimal(valeur) * 20).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / 20


def fmt(valeur):
    """1234.5 -> 1'234.50 (format suisse)."""
    texte = f"{chf(valeur):,.2f}"
    return texte.replace(",", "'")


def groupe4(texte):
    return " ".join(texte[i:i + 4] for i in range(0, len(texte), 4))


def groupe_qrr(ref):
    return ref[:2] + " " + " ".join(ref[i:i + 5] for i in range(2, len(ref), 5))


def totaux_facture(lignes):
    """Retourne (HT, TVA, TTC, détail par taux) ; TTC arrondi à 5 centimes."""
    par_taux = {}
    for ligne in lignes:
        montant = chf(Decimal(str(ligne["qte"])) * Decimal(str(ligne["prix"])))
        par_taux.setdefault(ligne["tva"], Decimal("0"))
        par_taux[ligne["tva"]] += montant
    ht = sum(par_taux.values(), Decimal("0"))
    detail = []
    tva = Decimal("0")
    for taux, base in sorted(par_taux.items()):
        t = chf(base * Decimal(str(taux)) / 100)
        detail.append((taux, base, t))
        tva += t
    ttc = arrondi_5ct(ht + tva)
    return chf(ht), chf(tva), chf(ttc), detail


# --------------------------------------------------------------------------
# Dessin
# --------------------------------------------------------------------------

def texte(c, x, y, chaine, taille=10, gras=False, couleur=black, droite=False):
    c.setFillColor(couleur)
    c.setFont("Helvetica-Bold" if gras else "Helvetica", taille)
    if droite:
        c.drawRightString(x, y, chaine)
    else:
        c.drawString(x, y, chaine)
    c.setFillColor(black)


def pied(c):
    texte(c, 20 * mm, 8 * mm, MENTION, 6.5, couleur=GRIS)


def entete(c, doc):
    f = doc["fournisseur"]
    texte(c, 20 * mm, HAUTEUR - 22 * mm, f["nom"], 14, gras=True)
    y = HAUTEUR - 28 * mm
    for ligne in [f"{f['rue']} {f['no']}", f"{f['npa']} {f['ville']}",
                  f.get("contact", ""), f.get("ide", "")]:
        if ligne:
            texte(c, 20 * mm, y, ligne, 9, couleur=GRIS)
            y -= 4.5 * mm
    # Destinataire (fenêtre à droite)
    y = HAUTEUR - 52 * mm
    for ligne in [HOTEL["nom"], doc.get("a_l_attention", "Comptabilité"),
                  f"{HOTEL['rue']} {HOTEL['no']}", f"{HOTEL['npa']} {HOTEL['ville']}"]:
        texte(c, 120 * mm, y, ligne, 10)
        y -= 5 * mm


def bloc_infos(c, y, infos):
    for libelle, valeur in infos:
        texte(c, 20 * mm, y, libelle, 9, couleur=GRIS)
        texte(c, 60 * mm, y, valeur, 9)
        y -= 5 * mm
    return y


def tableau_lignes(c, y, lignes, avec_tva, y_min, nouvelle_page):
    colonnes = [(20, "Désignation"), (120, "Qté"), (140, "Prix unit."), (170, "Montant")]
    if avec_tva:
        colonnes.insert(3, (157, "TVA"))

    def en_tete(y):
        for x, titre in colonnes:
            droite = titre != "Désignation"
            texte(c, (x + (12 if droite else 0)) * mm if titre != "Montant" else 190 * mm,
                  y, titre, 9, gras=True, droite=droite)
        c.line(20 * mm, y - 2 * mm, 190 * mm, y - 2 * mm)
        return y - 7 * mm

    y = en_tete(y)
    for ligne in lignes:
        if y < y_min:
            y = en_tete(nouvelle_page())
        montant = Decimal(str(ligne["qte"])) * Decimal(str(ligne["prix"]))
        texte(c, 20 * mm, y, ligne["designation"], 9)
        qte = ligne["qte"]
        qte_txt = f"{qte:g}" if isinstance(qte, float) else str(qte)
        if ligne.get("unite"):
            qte_txt += f" {ligne['unite']}"
        texte(c, 132 * mm, y, qte_txt, 9, droite=True)
        texte(c, 152 * mm, y, fmt(ligne["prix"]), 9, droite=True)
        if avec_tva:
            texte(c, 169 * mm, y, f"{ligne['tva']} %", 9, droite=True)
        texte(c, 190 * mm, y, fmt(montant), 9, droite=True)
        y -= 6 * mm
    c.line(20 * mm, y + 3 * mm, 190 * mm, y + 3 * mm)
    return y - 3 * mm


def dessiner_qr(c, payload, x, y, taille):
    qr = segno.make(payload, error="m", micro=False)
    matrice = list(qr.matrix)
    n = len(matrice)
    module = taille / n
    c.setFillColor(black)
    for i, rang in enumerate(matrice):
        for j, val in enumerate(rang):
            if val:
                c.rect(x + j * module, y + taille - (i + 1) * module,
                       module, module, stroke=0, fill=1)
    # Croix suisse (7 mm) au centre
    cote = 7 * mm
    cx, cy = x + taille / 2, y + taille / 2
    c.setFillColor(white)
    c.rect(cx - cote / 2 - 0.5 * mm, cy - cote / 2 - 0.5 * mm,
           cote + 1 * mm, cote + 1 * mm, stroke=0, fill=1)
    c.setFillColor(black)
    c.rect(cx - cote / 2, cy - cote / 2, cote, cote, stroke=0, fill=1)
    c.setFillColor(white)
    b, l = cote * 0.6, cote * 0.18
    c.rect(cx - l / 2, cy - b / 2, l, b, stroke=0, fill=1)
    c.rect(cx - b / 2, cy - l / 2, b, l, stroke=0, fill=1)
    c.setFillColor(black)


def payload_qr(f, qr):
    montant = f"{qr['montant']:.2f}" if qr.get("montant") is not None else ""
    lignes = [
        "SPC", "0200", "1", qr["iban"],
        "S", f["nom"], f["rue"], f["no"], f["npa"], f["ville"], "CH",
        "", "", "", "", "", "", "",
        montant, qr.get("monnaie", "CHF"),
        "S", HOTEL["nom"], HOTEL["rue"], HOTEL["no"], HOTEL["npa"], HOTEL["ville"], "CH",
        qr["type_ref"], qr.get("reference", ""), qr.get("message", ""), "EPD",
    ]
    return "\n".join(lignes)


def section_paiement(c, f, qr):
    """QR-facture en bas de page (105 mm) : récépissé + section paiement."""
    haut = 105 * mm
    c.setDash(2, 2)
    c.line(0, haut, LARGEUR, haut)
    c.line(62 * mm, 0, 62 * mm, haut)
    c.setDash()
    iban_aff = groupe4(qr["iban"])
    ref = qr.get("reference", "")
    ref_aff = groupe_qrr(ref) if qr["type_ref"] == "QRR" else groupe4(ref)
    montant = fmt(qr["montant"]) if qr.get("montant") is not None else ""

    def bloc(x, y, titre, lignes, t1=6, t2=8):
        texte(c, x, y, titre, t1, gras=True)
        y -= 3.5 * mm
        for l in lignes:
            texte(c, x, y, l, t2)
            y -= 3.5 * mm
        return y - 1.5 * mm

    compte = [iban_aff, f["nom"], f"{f['rue']} {f['no']}", f"{f['npa']} {f['ville']}"]
    payeur = [HOTEL["nom"], f"{HOTEL['rue']} {HOTEL['no']}", f"{HOTEL['npa']} {HOTEL['ville']}"]

    # Récépissé
    x = 5 * mm
    texte(c, x, haut - 10 * mm, "Récépissé", 11, gras=True)
    y = bloc(x, haut - 17 * mm, "Compte / Payable à", compte)
    if ref:
        y = bloc(x, y, "Référence", [ref_aff])
    bloc(x, y, "Payable par", payeur)
    texte(c, x, 32 * mm, "Monnaie", 6, gras=True)
    texte(c, x + 15 * mm, 32 * mm, "Montant", 6, gras=True)
    texte(c, x, 28 * mm, qr.get("monnaie", "CHF"), 8)
    texte(c, x + 15 * mm, 28 * mm, montant, 8)
    if not montant:
        c.rect(x + 15 * mm, 18 * mm, 30 * mm, 10 * mm)
    texte(c, 57 * mm, 12 * mm, "Point de dépôt", 6, gras=True, droite=True)

    # Section paiement
    x = 67 * mm
    texte(c, x, haut - 10 * mm, "Section paiement", 11, gras=True)
    dessiner_qr(c, payload_qr(f, qr), x, haut - 17 * mm - 46 * mm, 46 * mm)
    texte(c, x, 32 * mm, "Monnaie", 8, gras=True)
    texte(c, x + 15 * mm, 32 * mm, "Montant", 8, gras=True)
    texte(c, x, 27 * mm, qr.get("monnaie", "CHF"), 10)
    texte(c, x + 15 * mm, 27 * mm, montant, 10)
    if not montant:
        c.rect(x + 15 * mm, 13 * mm, 40 * mm, 15 * mm)
    x = 118 * mm
    y = bloc(x, haut - 10 * mm, "Compte / Payable à", compte, 8, 10)
    if ref:
        y = bloc(x, y, "Référence", [ref_aff], 8, 10)
    if qr.get("message"):
        y = bloc(x, y, "Informations supplémentaires", [qr["message"]], 8, 10)
    bloc(x, y, "Payable par", payeur, 8, 10)


def dessiner_facture(c, doc):
    f, qr = doc["fournisseur"], doc.get("qr")
    ht, tva, ttc, detail = totaux_facture(doc["lignes"])
    imprime = doc.get("imprime", {})
    ht_aff = imprime.get("ht", ht)
    tva_aff = imprime.get("tva", tva)
    ttc_aff = imprime.get("ttc", ttc)

    def nouvelle_page():
        pied(c)
        c.showPage()
        texte(c, 20 * mm, HAUTEUR - 20 * mm,
              f"{f['nom']} · {doc.get('titre', 'Facture')} {doc['numero']} (suite)", 9, couleur=GRIS)
        return HAUTEUR - 32 * mm

    entete(c, doc)
    texte(c, 20 * mm, HAUTEUR - 82 * mm, f"{doc.get('titre', 'Facture')} n° {doc['numero']}", 16, gras=True)
    infos = [("Date", doc["date"]), ("Échéance", doc["echeance"])]
    infos += doc.get("infos", [])
    y = bloc_infos(c, HAUTEUR - 92 * mm, infos)
    if doc.get("intro"):
        texte(c, 20 * mm, y - 2 * mm, doc["intro"], 9)
        y -= 6 * mm
    y = tableau_lignes(c, y - 6 * mm, doc["lignes"], True, 40 * mm, nouvelle_page)

    # Totaux
    if y < 70 * mm:
        y = nouvelle_page()
    texte(c, 150 * mm, y, "Total HT", 9, droite=True)
    texte(c, 190 * mm, y, fmt(ht_aff), 9, droite=True)
    y -= 5 * mm
    for taux, base, t in detail:
        texte(c, 150 * mm, y, f"TVA {taux} % sur {fmt(base)}", 9, droite=True)
        texte(c, 190 * mm, y, fmt(imprime.get("tva", t) if len(detail) == 1 else t), 9, droite=True)
        y -= 5 * mm
    if len(detail) > 1:
        texte(c, 150 * mm, y, "Total TVA", 9, droite=True)
        texte(c, 190 * mm, y, fmt(tva_aff), 9, droite=True)
        y -= 5 * mm
    c.line(120 * mm, y + 3 * mm, 190 * mm, y + 3 * mm)
    texte(c, 150 * mm, y - 1 * mm, "Total TTC (CHF)", 10, gras=True, droite=True)
    texte(c, 190 * mm, y - 1 * mm, fmt(ttc_aff), 10, gras=True, droite=True)
    y -= 10 * mm
    for ligne in doc.get("notes", []):
        texte(c, 20 * mm, y, ligne, 8.5, couleur=GRIS)
        y -= 4.5 * mm

    if qr:
        if y < 112 * mm:
            y = nouvelle_page()
        section_paiement(c, f, qr)
    pied(c)
    c.showPage()


def dessiner_offre(c, doc):
    f = doc["fournisseur"]

    def nouvelle_page():
        pied(c)
        c.showPage()
        texte(c, 20 * mm, HAUTEUR - 20 * mm, f"{f['nom']} · {doc['titre']} {doc['numero']} (suite)",
              9, couleur=GRIS)
        return HAUTEUR - 32 * mm

    entete(c, doc)
    texte(c, 20 * mm, HAUTEUR - 82 * mm, f"{doc['titre']} n° {doc['numero']}", 16, gras=True)
    texte(c, 20 * mm, HAUTEUR - 89 * mm, doc["objet"], 10)
    y = bloc_infos(c, HAUTEUR - 98 * mm,
                   [("Date", doc["date"]), ("Validité", doc["validite_texte"])] + doc.get("infos", []))
    y = tableau_lignes(c, y - 6 * mm, doc["lignes"], False, 40 * mm, nouvelle_page)
    total = sum(Decimal(str(l["qte"])) * Decimal(str(l["prix"])) for l in doc["lignes"])
    if y < 60 * mm:
        y = nouvelle_page()
    texte(c, 150 * mm, y, "Total HT (CHF)", 10, gras=True, droite=True)
    texte(c, 190 * mm, y, fmt(total), 10, gras=True, droite=True)
    y -= 5 * mm
    texte(c, 150 * mm, y, "TVA 8.1 % en sus", 9, droite=True, couleur=GRIS)
    y -= 12 * mm
    for ligne in doc.get("notes", []):
        texte(c, 20 * mm, y, ligne, 9)
        y -= 5 * mm
    pied(c)
    c.showPage()


def dessiner_courrier(c, doc):
    entete(c, doc)
    texte(c, 120 * mm, HAUTEUR - 78 * mm, f"{doc['lieu']}, le {doc['date']}", 10)
    texte(c, 20 * mm, HAUTEUR - 92 * mm, doc["objet"], 11, gras=True)
    y = HAUTEUR - 104 * mm
    for paragraphe in doc["corps"]:
        for ligne in paragraphe:
            texte(c, 20 * mm, y, ligne, 10)
            y -= 5.2 * mm
        y -= 3 * mm
    if doc.get("qr"):
        section_paiement(c, doc["fournisseur"], doc["qr"])
    pied(c)
    c.showPage()


DESSIN = {"facture": dessiner_facture, "offre": dessiner_offre, "autre": dessiner_courrier}


# --------------------------------------------------------------------------
# Réponses attendues (jeu de référence)
# --------------------------------------------------------------------------

def reponse(doc):
    r = {"type_attendu": doc["tri_attendu"], "fournisseur": doc["fournisseur"]["nom"],
         "date": doc["date"]}
    if doc["type"] == "facture":
        ht, tva, ttc, _ = totaux_facture(doc["lignes"])
        imprime = doc.get("imprime", {})
        r.update({
            "numero": doc["numero"],
            "montant_ht": float(imprime.get("ht", ht)),
            "tva": float(imprime.get("tva", tva)),
            "montant_ttc": float(imprime.get("ttc", ttc)),
        })
        qr = doc.get("qr")
        r["qr"] = None if not qr else {
            "iban": qr["iban"],
            "montant": qr.get("montant") and float(qr["montant"]),
            "reference": qr.get("reference") or None,
        }
    elif doc["type"] == "offre":
        r.update({"numero": doc["numero"], "validite": doc["validite"],
                  "lignes": [{"designation": l["designation"], "quantite": l["qte"],
                              "prix": l["prix"]} for l in doc["lignes"]]})
    r["statut_attendu"] = doc["statut_attendu"]
    r["pourquoi"] = doc["pourquoi"]
    return r


# --------------------------------------------------------------------------
# Production
# --------------------------------------------------------------------------

def main():
    from documents_data import INDIVIDUELS, LOTS

    (SORTIE / "individuels").mkdir(parents=True, exist_ok=True)
    (SORTIE / "lots").mkdir(parents=True, exist_ok=True)
    reponses = {"individuels": {}, "lots": {}}

    for nom, doc in INDIVIDUELS.items():
        c = canvas.Canvas(str(SORTIE / "individuels" / f"{nom}.pdf"), pagesize=A4)
        c.setTitle(nom)
        DESSIN[doc["type"]](c, doc)
        c.save()
        reponses["individuels"][f"{nom}.pdf"] = reponse(doc)

    for nom, docs in LOTS.items():
        c = canvas.Canvas(str(SORTIE / "lots" / f"{nom}.pdf"), pagesize=A4)
        c.setTitle(nom)
        contenu = []
        for doc in docs:
            debut = c.getPageNumber()
            DESSIN[doc["type"]](c, doc)
            fin = c.getPageNumber() - 1
            r = reponse(doc)
            r["pages"] = [debut, fin]
            contenu.append(r)
        c.save()
        reponses["lots"][f"{nom}.pdf"] = contenu

    (SORTIE / "reponses.json").write_text(
        json.dumps(reponses, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(INDIVIDUELS)} documents individuels, {len(LOTS)} lots -> {SORTIE}")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()

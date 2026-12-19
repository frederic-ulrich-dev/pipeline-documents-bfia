"""Section paiement d'une QR-facture suisse (SPC 0200) : IBAN, références et dessin."""

import segno
from reportlab.lib.units import mm

TABLE_MOD10 = (0, 9, 4, 6, 8, 2, 7, 1, 3, 5)
ETABLISSEMENTS = (704, 711, 726, 748, 765, 779, 783, 790)
TEXTES = {
    "fr": {"recu": "Récépissé", "section": "Section paiement", "compte": "Compte / Payable à",
           "reference": "Référence", "infos": "Informations supplémentaires", "par": "Payable par",
           "monnaie": "Monnaie", "montant": "Montant", "depot": "Point de dépôt",
           "detacher": "À détacher avant le versement"},
    "de": {"recu": "Empfangsschein", "section": "Zahlteil", "compte": "Konto / Zahlbar an",
           "reference": "Referenz", "infos": "Zusätzliche Informationen", "par": "Zahlbar durch",
           "monnaie": "Währung", "montant": "Betrag", "depot": "Annahmestelle",
           "detacher": "Vor der Einzahlung abzutrennen"},
    "it": {"recu": "Ricevuta", "section": "Sezione pagamento", "compte": "Conto / Pagabile a",
           "reference": "Riferimento", "infos": "Informazioni supplementari", "par": "Pagabile da",
           "monnaie": "Valuta", "montant": "Importo", "depot": "Punto di accettazione",
           "detacher": "Da staccare prima del versamento"},
}


def en_chiffres(texte):
    return "".join(str(int(c, 36)) for c in texte)


def cle_97(texte):
    return 98 - int(en_chiffres(texte)) % 97


def iban_valide(iban):
    return int(en_chiffres(iban[4:] + iban[:4])) % 97 == 1


def creer_iban(rng, qr_iban=False):
    iid = rng.randint(30000, 31999) if qr_iban else rng.choice(ETABLISSEMENTS)
    bban = f"{iid:05d}" + "".join(rng.choice("0123456789") for _ in range(12))
    return f"CH{cle_97(bban + 'CH00'):02d}{bban}"


def cle_mod10(chiffres):
    report = 0
    for chiffre in chiffres:
        report = TABLE_MOD10[(report + int(chiffre)) % 10]
    return (10 - report) % 10


def creer_qrr(rng):
    corps = "".join(rng.choice("0123456789") for _ in range(26))
    return corps + str(cle_mod10(corps))


def creer_scor(rng):
    corps = "".join(rng.choice("0123456789ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(rng.randint(7, 15)))
    return f"RF{cle_97(corps + 'RF00'):02d}{corps}"


def scor_valide(reference):
    return int(en_chiffres(reference[4:] + reference[:4])) % 97 == 1


def charge_utile(paiement):
    c, d = paiement["creancier"], paiement["debiteur"]
    lignes = ["SPC", "0200", "1", paiement["iban"],
              "S", c["nom"], c["rue"], c["numero"], c["npa"], c["ville"], "CH",
              "", "", "", "", "", "", "",
              paiement["montant"] or "", paiement["devise"],
              "S", d["nom"], d["rue"], d["numero"], d["npa"], d["ville"], "CH",
              paiement["type_reference"], paiement["reference"] or "", paiement["message"], "EPD"]
    return "\r\n".join(lignes)


def lu_attendu(paiement):
    """Ce que lecture.paiement doit rendre pour ce QR."""
    return {"iban": paiement["iban"], "montant": paiement["montant"] or None,
            "devise": paiement["devise"], "reference": paiement["reference"] or None}


def grouper(texte, taille=4):
    return " ".join(texte[i:i + taille] for i in range(0, len(texte), taille))


def afficher_reference(paiement):
    reference = paiement["reference"]
    if paiement["type_reference"] == "QRR":
        return reference[:2] + " " + grouper(reference[2:], 5)
    return grouper(reference)


def afficher_montant(montant):
    entier, decimales = montant.split(".")
    groupes = []
    while entier:
        groupes.insert(0, entier[-3:])
        entier = entier[:-3]
    return " ".join(groupes) + "." + decimales


def adresse(partie):
    return [partie["nom"], f"{partie['rue']} {partie['numero']}", f"{partie['npa']} {partie['ville']}"]


def dessiner_qr(c, contenu, x, y, cote=46 * mm):
    code = segno.make(contenu, error="m", boost_error=False, encoding="utf-8", micro=False)
    module = cote / len(code.matrix)
    trace = c.beginPath()
    for i, rangee in enumerate(code.matrix):
        j = 0
        while j < len(rangee):
            if not rangee[j]:
                j += 1
                continue
            fin = j
            while fin < len(rangee) and rangee[fin]:
                fin += 1
            trace.rect(x + j * module, y + cote - (i + 1) * module, (fin - j) * module + 0.02, module + 0.02)
            j = fin
    c.setFillColorRGB(0, 0, 0)
    c.drawPath(trace, stroke=0, fill=1)
    centre_x, centre_y = x + cote / 2, y + cote / 2
    for couleur, demi in ((1, 3.5), (0, 3.1)):
        c.setFillGray(couleur)
        c.rect(centre_x - demi * mm, centre_y - demi * mm, 2 * demi * mm, 2 * demi * mm, stroke=0, fill=1)
    c.setFillGray(1)
    c.rect(centre_x - 0.6 * mm, centre_y - 1.9 * mm, 1.2 * mm, 3.8 * mm, stroke=0, fill=1)
    c.rect(centre_x - 1.9 * mm, centre_y - 0.6 * mm, 3.8 * mm, 1.2 * mm, stroke=0, fill=1)
    c.setFillGray(0)


def coins(c, x, y, largeur, hauteur, bras=3 * mm):
    c.setLineWidth(0.75)
    for cx, cy, dx, dy in ((x, y, 1, 1), (x + largeur, y, -1, 1), (x, y + hauteur, 1, -1),
                           (x + largeur, y + hauteur, -1, -1)):
        c.line(cx, cy, cx + dx * bras, cy)
        c.line(cx, cy, cx, cy + dy * bras)


def rubrique(c, x, y, titre, lignes, taille_titre, taille_texte):
    c.setFont("Helvetica-Bold", taille_titre)
    c.drawString(x, y, titre)
    y -= taille_texte + 1
    c.setFont("Helvetica", taille_texte)
    for ligne in lignes:
        c.drawString(x, y, ligne)
        y -= taille_texte + 1
    return y - taille_texte * 0.6


def dessiner_bulletin(c, paiement, langue):
    t = TEXTES[langue]
    reference = paiement["reference"] and afficher_reference(paiement)
    montant = paiement["montant"] and afficher_montant(paiement["montant"])
    compte = [grouper(paiement["iban"])] + adresse(paiement["creancier"])
    c.saveState()
    c.setStrokeGray(0)
    c.setLineWidth(0.5)
    c.setDash(2, 2)
    c.line(0, 105 * mm, 210 * mm, 105 * mm)
    c.line(62 * mm, 0, 62 * mm, 105 * mm)
    c.setDash()
    c.setFont("ZapfDingbats", 9)
    c.drawString(6 * mm, 103.7 * mm, "\u2702")
    c.setFont("Helvetica", 6)
    c.drawCentredString(105 * mm, 106.5 * mm, t["detacher"])

    c.setFont("Helvetica-Bold", 11)
    c.drawString(5 * mm, 95 * mm, t["recu"])
    y = rubrique(c, 5 * mm, 89 * mm, t["compte"], compte, 6, 8)
    if reference:
        y = rubrique(c, 5 * mm, y, t["reference"], [reference], 6, 8)
    rubrique(c, 5 * mm, y, t["par"], adresse(paiement["debiteur"]), 6, 8)
    c.setFont("Helvetica-Bold", 6)
    c.drawString(5 * mm, 37 * mm, t["monnaie"])
    c.drawString(18 * mm, 37 * mm, t["montant"])
    c.setFont("Helvetica", 8)
    c.drawString(5 * mm, 33 * mm, paiement["devise"])
    if montant:
        c.drawString(18 * mm, 33 * mm, montant)
    else:
        coins(c, 27 * mm, 25 * mm, 30 * mm, 10 * mm)
    c.setFont("Helvetica-Bold", 6)
    c.drawRightString(57 * mm, 18 * mm, t["depot"])

    c.setFont("Helvetica-Bold", 11)
    c.drawString(67 * mm, 95 * mm, t["section"])
    dessiner_qr(c, charge_utile(paiement), 67 * mm, 42 * mm)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(67 * mm, 36 * mm, t["monnaie"])
    c.drawString(82 * mm, 36 * mm, t["montant"])
    c.setFont("Helvetica", 10)
    c.drawString(67 * mm, 31 * mm, paiement["devise"])
    if montant:
        c.drawString(82 * mm, 31 * mm, montant)
    else:
        coins(c, 75 * mm, 13 * mm, 40 * mm, 15 * mm)
    y = rubrique(c, 118 * mm, 97 * mm, t["compte"], compte, 8, 10)
    if reference:
        y = rubrique(c, 118 * mm, y, t["reference"], [reference], 8, 10)
    if paiement["message"]:
        y = rubrique(c, 118 * mm, y, t["infos"], [paiement["message"]], 8, 10)
    rubrique(c, 118 * mm, y, t["par"], adresse(paiement["debiteur"]), 8, 10)
    c.restoreState()

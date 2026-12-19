import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from controle import TOLERANCE_ARRONDI


CENTIME = Decimal("0.01")
SOMME = r"[+\-−]?(?:\d{1,3}(?:['’ ]\d{3}){1,3}|\d{1,12})(?:[.,](?:\d{1,2}|[–-]))?"
PRIX = rf"(?:CHF )?({SOMME})(?: CHF)?"
ARTICLE = re.compile(rf"([+−-]?\d{{1,12}}(?:[.,]\d{{1,6}})?) {PRIX} {PRIX}", re.I)
ENTETE = re.compile(
    r"(?:désignation|description|article|libellé|bezeichnung|beschreibung)\b.*"
    r"\b(?:qté|quantité|menge|anzahl)\b.*(?:prix|preis).*(?:montant|total|betrag)(?: +CHF)?", re.I
)
TOTAUX = {
    "ht": (re.compile(rf"(?:total |montant |summe )?(?:hors (?:taxes?|TVA)|H\.?T\.?|"
                      rf"exkl\.? (?:MWST|Mehrwertsteuer)|netto) *:? *{PRIX}", re.I), "Total hors taxes"),
    "tva": (re.compile(rf"(?:montant |total )?(?:TVA|MWST\.?|Mehrwertsteuer)"
                       rf"(?: +(\d{{1,2}}(?:[.,]\d{{1,3}})?) *%)? *:? *{PRIX}", re.I), "Montant de TVA"),
    "ttc": (re.compile(rf"(?:total(?: (?:à payer|ttc|zu bezahlen|inkl\.? MWST))?|"
                       rf"montant TTC|TTC|gesamtbetrag|rechnungsbetrag) *:? *{PRIX}", re.I), "Total TTC"),
}
DATE = re.compile(r"(?:date(?: d['’]émission)?|datum|rechnungsdatum) *:? *"
                  r"(\d{1,2}[./]\d{1,2}[./]\d{4}|\d{4}-\d\d-\d\d)", re.I)
NUMERO = re.compile(r"(?:facture|offre|devis|rechnung|angebot|offerte) +(?:n[°ºo]|nr)\.?"
                    r" *:? *([\w./-]{1,40})", re.I)
ECHEANCE = re.compile(r"(?:[ée]chéance|délai de paiement|zahlbar|zahlungsfrist|fällig) *:? +(.+)", re.I)
AUTRE_DEVISE = re.compile(r"\b(?:EUR|euros?|USD|GBP|CAD|JPY)\b|[€$£¥]", re.I)
CLAUSES = (
    (r"valable jusqu['’]au|validité|gültig bis|gültigkeit", "validite", "Validité de l’offre",
     "Cette mention donne la limite de validité du prix proposé.",
     "Si le délai est passé, demander une offre actualisée."),
    (r"objet|betreff", "objet", "Objet du document",
     "Ce libellé précise la demande à laquelle se rapporte le document.",
     "Retrouver la demande correspondante dans les dossiers de l’hôtel."),
    (r"délai(?: de livraison)?|lieferfrist|lieferzeit", "delai", "Délai annoncé",
     "Ce délai sert à planifier la livraison ou la mise en service.",
     "Vérifier le point de départ du délai et les disponibilités de l’hôtel."),
    (r"garantie|gewährleistung", "garantie", "Garantie",
     "Cette clause précise la couverture proposée.",
     "Vérifier sa date de début et les exclusions avant de commander."),
    (r"conditions(?: de paiement)?|zahlungsbedingungen", "conditions", "Conditions de règlement",
     "L’offre fixe les étapes du règlement si l’hôtel passe commande.",
     "Faire valider les échéances et tout acompte avant de s’engager."),
)
PAIEMENT = re.compile(r"^(?:compte|référence|konto|referenz|zahlbar an)\b|\b(?:IBAN|SWIFT|BIC)\b|"
                       r"\b(?:CH|LI|RF) *\d{2}|(?<!\d)(?:\d[ -]?){16,}", re.I)


def annoter(zone, champ, titre, valeur, detail, etat="description", action=None):
    zone.update(champ=champ, titre=titre, valeur=valeur, detail=detail, etat=etat)
    if action:
        zone["action"] = action


def decimal(valeur):
    brut = re.sub(r"['’ ]", "", valeur).replace("−", "-").replace(",", ".")
    return Decimal(re.sub(r"\.[–-]$", ".00", brut))


def francs(prix):
    return f"{prix:,.2f} CHF".replace(",", "’")


def arrondir(valeur):
    return valeur.quantize(CENTIME, rounding=ROUND_HALF_UP)


def identifier_date(texte):
    correspondance = DATE.fullmatch(texte)
    if correspondance:
        brut = correspondance[1]
        try:
            if "-" in brut:
                return date.fromisoformat(brut)
            return datetime.strptime(brut.replace("/", "."), "%d.%m.%Y").date()
        except ValueError:
            return None


def echeance(zone, mention, emission):
    jours = re.fullmatch(r"(?:innert )?(\d{1,3}) (?:jours?|Tagen?)(?: net)?", mention, re.I)
    detail = "Le fournisseur précise quand il attend le règlement."
    if re.fullmatch(r"à réception|bei erhalt", mention, re.I):
        detail = "Le délai dépend de la réception de la facture. La date d’émission seule ne suffit pas."
    elif jours and emission:
        duree = timedelta(days=int(jours[1]))
        if date.max - emission >= duree:
            fin = emission + duree
            detail = (f"Si le délai court depuis le {emission:%d.%m.%Y}, "
                      f"il aboutit au {fin:%d.%m.%Y} en jours calendaires.")
    annoter(zone, "echeance", "Échéance de paiement", mention, detail,
            action="Vérifier la date de départ du délai avant de planifier le règlement.")


def mentions(zone, texte, emission):
    if jour := identifier_date(texte):
        annoter(zone, "date", "Date du document", f"{jour:%d.%m.%Y}",
                "Cette date situe l’émission du document. La date de réception peut être différente.")
    elif numero := NUMERO.fullmatch(texte):
        annoter(zone, "numero", "Numéro du document", numero[1],
                "L’émetteur identifie cette pièce avec ce numéro.",
                action="Rechercher le même numéro chez ce fournisseur pour éviter une double saisie.")
    elif terme := ECHEANCE.fullmatch(texte):
        echeance(zone, terme[1], emission)
    elif re.search(r"licence renouvelable|lizenz.*verlänger", texte, re.I):
        annoter(zone, "renouvellement", "Renouvellement", texte,
                "Le renouvellement peut entraîner de nouveaux frais.",
                action="Distinguer le coût récurrent de la licence des frais de mise en service.")
    elif re.search(r"montant.*pas imprimé.*reporter le total", texte, re.I):
        annoter(zone, "consigne", "Consigne du fournisseur", "Montant à reporter",
                "Le fournisseur demande de reporter le total. Un champ vide ne signifie pas zéro.",
                action="Faire vérifier le TTC imprimé avant toute saisie.")
    else:
        for libelle, champ, titre, detail, action in CLAUSES:
            if clause := re.fullmatch(rf"(?:{libelle})(?: *: *| +)(.+)", texte, re.I):
                annoter(zone, champ, titre, clause[1], detail, action=action)
                break


def invitation(zone, texte):
    if terme := re.search(r"\b(?:cotisation|mitgliedsbeitrag|jahresbeitrag)\b", texte, re.I):
        prix = re.search(rf"\bCHF ({SOMME})|({SOMME}) CHF\b", texte[terme.end():], re.I)
        valeur = francs(decimal(prix[1] or prix[2])) if prix else "Cotisation mentionnée"
        future = re.search(r"sera facturée|wird .*in rechnung gestellt", texte, re.I)
        titre = "Cotisation à venir" if future else "Cotisation"
        detail = texte
        if future:
            detail += " Cette mention annonce une facture à venir. Aucun paiement immédiat pour cette cotisation."
        annoter(zone, "cotisation", titre, valeur, detail,
                action="Distinguer le prix de la participation de la cotisation à l’association.")
    elif limite := re.search(r"(?:inscrire|inscription|anmeldung|anmelden) +(.+)", texte, re.I):
        annoter(zone, "inscription", "Inscription", limite[1].rstrip("."),
                "Cette limite concerne la réponse à l’invitation.",
                action="Vérifier la disponibilité des participants avant de répondre.")
    elif re.search(r"\d{1,2}\.?\s+\w+ \d{4} .*\d{1,2} *(?:h|:|Uhr)|"
                   r"\d{1,2}[./]\d{1,2}[./]\d{4} .*\d{1,2} *(?:h|:|Uhr)", texte, re.I):
        annoter(zone, "evenement", "Date et lieu de rencontre", texte.rstrip("."),
                "Ces indications situent la rencontre annoncée dans l’invitation.",
                action="Vérifier la date, le lieu et les horaires avant de réserver ce créneau.")
    elif re.search(r"\b(?:convier|invitons|einladen)\b", texte, re.I):
        annoter(zone, "objet", "Objet de l’invitation", texte.rstrip(","),
                "L’expéditeur annonce la raison de cette rencontre.")


def lire_article(texte, tableau):
    candidats = []
    for debut in re.finditer(r" (?=[+−-]?\d)", texte):
        colonnes = ARTICLE.fullmatch(texte, debut.end())
        if not colonnes:
            continue
        nom = texte[:debut.start()]
        if not re.search(r"[^\W\d_]", nom):
            continue
        decimales = sum("." in v or "," in v for v in colonnes.group(2, 3))
        if not tableau and decimales != 2:
            continue
        quantite, prix, montant = map(decimal, colonnes.groups())
        exact = arrondir(quantite * prix) == montant
        candidats.append(((decimales, exact), (nom, quantite, prix, montant)))
    if candidats:
        meilleure = max(score for score, _ in candidats)
        choix = [ligne for score, ligne in candidats if score == meilleure]
        if len(choix) == 1:
            return choix[0]


def article(zone, donnees, problemes):
    nom, quantite, prix, montant = donnees
    zone["article"] = {"designation": nom, "quantite": f"{quantite:f}", "prix": f"{prix:.2f}"}
    calcule = arrondir(quantite * prix)
    detail = f"{nom}. {quantite:f} × {francs(prix)} = {francs(calcule)}."
    titre, etat, action = "Montant de la ligne", "controle", None
    if montant < 0:
        titre = "Déduction"
        detail += f" Cette ligne réduit le total de {francs(-montant)}."
        action = "Vérifier que les conditions de la déduction sont réunies."
    if calcule != montant:
        etat = "anomalie"
        ecart = francs(abs(calcule - montant))
        problemes.append(f"Écart de {ecart} sur la ligne « {nom} »")
        detail += f" Le montant imprimé diffère de {ecart}."
        action = "Contrôler la quantité, le prix unitaire et une éventuelle remise."
    annoter(zone, "ligne", titre, francs(montant), detail, etat, action)
    return montant


def expliquer_ht(zone, lignes, complet, problemes):
    if not lignes or not complet:
        zone.update(etat="incertain", detail="La lecture du tableau est incomplète. La somme reste à confirmer.",
                    action="Reprendre les lignes du PDF avant de conclure.")
        return
    montants = [montant for _, montant in lignes]
    somme = sum(montants)
    deductions = -sum(m for m in montants if m < 0)
    detail = (f"La ligne lue indique {francs(somme)} hors taxes." if len(montants) == 1
              else f"Les {len(montants)} lignes lues totalisent {francs(somme)} hors taxes.")
    if deductions:
        detail += f" Avant déduction de {francs(deductions)}, la somme atteint {francs(somme + deductions)}."
    ecart = abs(somme - Decimal(zone["nombre"]))
    if ecart:
        motif = f"Écart de {francs(ecart)} entre la somme des lignes et le HT"
        problemes.append(motif)
        zone.update(etat="anomalie", detail=detail + " " + motif + ".",
                    action="Vérifier les lignes, les remises et les frais éventuels.")
    else:
        zone.update(etat="controle", detail=detail + " Le total imprimé concorde.")
        for ligne, montant in lignes:
            if montant < 0 and ligne["etat"] == "controle":
                ligne["detail"] += (f" Le total HT passe de {francs(somme - montant)} "
                                    f"à {francs(somme)} avec cette déduction.")


def verifier_ttc(candidats, problemes):
    valeurs = list(dict.fromkeys(Decimal(zone["nombre"]) for zone, _ in candidats))
    if len(valeurs) < 2:
        return
    motif = "Plusieurs totaux TTC différents figurent sur le document"
    problemes.append(motif)
    detail = f"{motif}, dont {francs(valeurs[0])} et {francs(valeurs[1])}."
    for zone, _ in candidats:
        zone.update(etat="incertain", detail=detail, action="Identifier le total applicable sur l’original.")


def expliquer_taxe(totaux, problemes):
    if len(totaux["ht"]) != 1 or len(totaux["tva"]) != 1:
        return
    ht = Decimal(totaux["ht"][0][0]["nombre"])
    zone, taux = totaux["tva"][0]
    taxe = Decimal(zone["nombre"])
    if taux:
        estime = arrondir(ht * decimal(taux) / 100)
        zone["detail"] = f"{francs(ht)} × {taux} % = {francs(estime)} après arrondi au centime."
        if estime == taxe:
            zone["etat"] = "controle"
        else:
            zone.update(etat="incertain", action="Vérifier quelle part du montant HT est soumise à ce taux.")
    if len(totaux["ttc"]) != 1:
        return
    total = totaux["ttc"][0][0]
    ecart = abs(ht + taxe - Decimal(total["nombre"]))
    detail = f"HT + TVA = {francs(ht)} + {francs(taxe)} = {francs(ht + taxe)}."
    if ecart > TOLERANCE_ARRONDI:
        motif = f"HT + TVA et TTC diffèrent de {francs(ecart)}"
        problemes.append(motif)
        total.update(etat="anomalie", detail=f"{detail} {motif}.",
                     action="Comparer les montants imprimés et demander une clarification.")
    else:
        if ecart:
            detail += (f" L’écart de {francs(ecart)} reste dans la tolérance "
                       f"d’arrondi de {francs(TOLERANCE_ARRONDI)}.")
        total.update(etat="controle", detail=detail)


def preparer_lignes(zones):
    paiement = None
    for zone in zones:
        if zone["type"] != "texte" or zone.get("champ"):
            yield zone, ""
            continue
        texte = " ".join(zone["texte"].split())
        if re.search(r"^(?:récépissé|section paiement|empfangsschein|zahlteil)\b", texte, re.I):
            paiement = zone["page"]
        if len(texte) > 500 or zone["page"] == paiement or PAIEMENT.search(texte):
            texte = ""
        yield zone, texte


def relever_total(zone, texte, totaux):
    for champ, (regle, titre) in TOTAUX.items():
        if match := regle.fullmatch(texte):
            somme = decimal(match.groups()[-1])
            annoter(zone, champ, titre, francs(somme), "Ce montant figure sur le document.")
            zone["nombre"] = f"{somme:.2f}"
            totaux[champ].append((zone, match[1] if champ == "tva" else None))
            return champ


def expliquer(zones, nature):
    problemes = []
    lectures = list(preparer_lignes(zones))
    dates = {jour for _, texte in lectures if (jour := identifier_date(texte))}
    emission = dates.pop() if len(dates) == 1 else None
    commercial = nature in ("facture", "offre") or any(ENTETE.fullmatch(t) for _, t in lectures)
    chiffrer = commercial and not any(AUTRE_DEVISE.search(t) for _, t in lectures)
    lignes, totaux = [], defaultdict(list)
    tableau = complet = False
    for zone, texte in lectures:
        if not texte:
            complet = False
            continue
        if chiffrer and ENTETE.fullmatch(texte):
            annoter(zone, "colonnes", "Comment lire une ligne", "Quantité × prix unitaire",
                    "La dernière colonne indique le montant imprimé pour chaque prestation.")
            if not tableau:
                tableau = complet = True
                lignes = []
            continue
        if chiffrer and (champ := relever_total(zone, texte, totaux)):
            if champ == "ht" and (tableau or lignes):
                expliquer_ht(zone, lignes, complet, problemes)
            tableau = complet = False
            lignes = []
            continue
        if chiffrer and (donnees := lire_article(texte, tableau)):
            lignes.append((zone, article(zone, donnees, problemes)))
            continue
        complet = False
        mentions(zone, texte, emission)
        if nature in ("autre", "incertain") and not zone.get("champ"):
            invitation(zone, texte)
    verifier_ttc(totaux["ttc"], problemes)
    expliquer_taxe(totaux, problemes)
    return problemes

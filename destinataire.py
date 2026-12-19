import re
import unicodedata

from etablissement import DESTINATAIRE


LIBELLES = {"nom": "Nom", "rue": "Rue", "numero": "Numéro", "npa": "NPA", "localite": "Localité"}
TITRES = {"controle": "Destinataire conforme", "anomalie": "Destinataire différent",
          "incertain": "Destinataire à confirmer"}
FACTURATION = re.compile(
    r"^(?:adresse (?:de )?facturation|facturation|factur[ée]e? [àa]|destinataire|"
    r"client(?! (?:n[°ºo]|num[ée]ro|\d))|"
    r"rechnungsadresse|rechnung an|empf[äa]nger|bill to)\b[\s:–-]*", re.I)
AUTRE_BLOC = re.compile(
    r"^(?:adresse (?:de |du )?(?:livraison|fournisseur)|livraison|livr(?:er|[ée]e?) [àa]|"
    r"exp[ée]diteur|[ée]metteur|fournisseur|payable (?:par|[àa])|compte / payable|"
    r"lieferadresse|lieferant|absender|zahlbar (?:durch|an)|ship to|supplier)\b", re.I)
SERVICE = r"(?:c/o +)?(?:service +)?comptabilit[ée]"
LOCALITE = r"(?P<npa>\d{4}) +(?P<localite>[^\W\d_][^\d,;:]{0,50})$"
ADRESSE = re.compile(
    r"(?P<nom>.{1,120}?) +(?:" + SERVICE + r" +)?"
    r"(?P<rue>(?:route|rue|chemin|avenue|place|boulevard|quai|all[ée]e|impasse|passage|"
    r"rte\.?|av\.?|ch\.?) +.{1,100}?) +(?P<numero>\d{1,5}[a-z]?) +"
    r"(?:CH[ -]*)?" + LOCALITE, re.I)


def normaliser(texte):
    decompose = unicodedata.normalize("NFKD", texte.casefold())
    return "".join(c for c in decompose if c.isalnum())


def formater(adresse):
    return "{nom}, {rue} {numero}, {npa} {localite}".format_map(adresse)


def colonnes(zones):
    groupes = []
    actifs = []
    for zone in zones:
        if zone["type"] != "texte" or not zone["texte"].strip():
            continue
        x, y = zone["rect"][:2]
        actifs = [g for g in actifs if g[-1].get("page") == zone.get("page")
                  and y - g[-1]["rect"][1] <= 0.06]
        for groupe in actifs:
            if abs(x - groupe[0]["rect"][0]) <= 0.065:
                groupe.append(zone)
                break
        else:
            groupe = [zone]
            groupes.append(groupe)
            actifs.append(groupe)
    return groupes


def lire_bloc(lignes, explicite):
    brut = " ".join(texte for _, texte in lignes)
    correspondance = ADRESSE.fullmatch(brut)
    if not correspondance or re.fullmatch(SERVICE, correspondance["nom"], re.I):
        return None
    adresse = correspondance.groupdict()
    identique = {k: normaliser(v) == normaliser(DESTINATAIRE[k]) for k, v in adresse.items()}
    if not explicite and not (identique["nom"] or (identique["rue"] and identique["npa"])):
        return None
    return adresse, [identifiant for identifiant, _ in lignes]


def candidats(zones):
    etiquetes = []
    entetes = []
    adresse_annoncee = False
    for groupe in colonnes(zones):
        explicite = exclu = False
        lignes = []
        for zone in groupe:
            texte = unicodedata.normalize("NFC", " ".join(zone["texte"].replace(",", " ").split()))
            if AUTRE_BLOC.match(texte):
                exclu = True
                lignes.clear()
                continue
            etiquette = FACTURATION.match(texte)
            if etiquette:
                adresse_annoncee = explicite = True
                exclu = False
                lignes.clear()
                texte = texte[etiquette.end():]
                if AUTRE_BLOC.match(texte):
                    return []
            if exclu or not texte or (not explicite and zone["rect"][1] > 0.55):
                continue
            if len(texte) > 300 or texte.casefold() in ("facture", "offre", "rechnung"):
                lignes.clear()
                continue
            lignes.append((zone["id"], texte))
            lignes = lignes[-8:]
            if not re.search(LOCALITE, " ".join(t for _, t in lignes[-2:])):
                continue
            bloc = lire_bloc(lignes, explicite)
            if bloc:
                (etiquetes if explicite else entetes).append(bloc)
            explicite = False
            lignes.clear()
    return etiquetes if adresse_annoncee else entetes


def resultat(etat, detail, action, valeur="", ids=()):
    return {
        "etat": etat, "titre": TITRES[etat], "valeur": valeur,
        "attendu": formater(DESTINATAIRE), "detail": detail, "action": action, "ids": list(ids),
    }


def verifier_destinataire(zones, extrait=None):
    adresses = candidats(zones)
    if not adresses:
        return resultat("incertain", "Le nom et l’adresse complète de facturation ne sont pas identifiables.",
                        "Vérifier le destinataire sur l’original.")
    adresse, ids = adresses[0]
    valeur = formater(adresse)
    if any(normaliser(formater(autre)) != normaliser(valeur) for autre, _ in adresses[1:]):
        return resultat("incertain", "Plusieurs destinataires de facturation différents apparaissent.",
                        "Identifier la bonne adresse sur l’original.")
    ecarts = [f"{nom} « {adresse[k]} » au lieu de « {DESTINATAIRE[k]} »"
              for k, nom in LIBELLES.items() if normaliser(adresse[k]) != normaliser(DESTINATAIRE[k])]
    if ecarts:
        return resultat("anomalie", " · ".join(ecarts) + ".",
                        "Vérifier le destinataire avec l’émetteur avant de poursuivre.", valeur, ids)
    if extrait:
        divergences = [nom for k, nom in LIBELLES.items() if extrait.get(k)
                       and normaliser(extrait[k]) != normaliser(adresse[k])]
        if divergences:
            return resultat("incertain", "Désaccord entre le texte et le modèle sur les champs suivants. "
                            + ", ".join(divergences) + ".",
                            "Comparer ces champs avec l’original.", valeur, ids)
    return resultat("controle", "Le nom, la rue, le numéro, le NPA et la localité correspondent à l’établissement.",
                    "", valeur, ids)

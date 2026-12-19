"""Contenu des documents fictifs. Tout est inventé.

Chaque document indique le tri attendu (« facture », « offre » ou
« à trier à la main ») et le statut attendu (« ok » ou « à vérifier »),
avec la raison : c'est le jeu de référence pour tester l'application.
"""

from decimal import Decimal

from generer_documents import fmt, groupe4, iban_ch, reference_qrr, reference_scor, totaux_facture


def F(nom, rue, no, npa, ville, contact="", ide=""):
    return {"nom": nom, "rue": rue, "no": no, "npa": npa, "ville": ville,
            "contact": contact, "ide": ide}


def L(designation, qte, prix, tva=8.1, unite=""):
    return {"designation": designation, "qte": qte, "prix": prix, "tva": tva, "unite": unite}


def ttc(lignes):
    return totaux_facture(lignes)[2]


# --------------------------------------------------------------------------
# Fournisseurs (inventés)
# --------------------------------------------------------------------------

FROMAGERIE = F("Fromagerie des Dents Blanches Sàrl", "Route de Morgins", "8", "1872", "Troistorrents",
               "Tél. 024 555 10 20 · fromagerie-db.example", "CHE-111.222.333 TVA")
BLANCHISSERIE = F("Blanchisserie Alpine Services SA", "Zone industrielle des Ilettes", "14", "1870",
                  "Monthey", "Tél. 024 555 30 40 · blanchisserie-alpine.example", "CHE-222.333.444 TVA")
ELECTRICIEN = F("Électricité Morand & Fils Sàrl", "Rue du Bourg", "3", "1874", "Champéry",
                "Tél. 024 555 50 60", "CHE-333.444.555 TVA")
CAVE = F("Cave du Coteau d'Or SA", "Chemin des Vignes", "22", "1860", "Aigle",
         "Tél. 024 555 70 80 · cave-coteau-or.example", "CHE-444.555.666 TVA")
LOGICIEL = F("ResaNuage SA", "Avenue de la Gare", "50", "1950", "Sion",
             "support@resanuage.example", "CHE-555.666.777 TVA")
EPICERIE = F("Épicerie fine Vallon Gourmand", "Place Centrale", "5", "1873", "Val-d'Illiez",
             "Tél. 024 555 90 10", "CHE-666.777.888 TVA")
MENUISERIE = F("Menuiserie du Grand-Pré Sàrl", "Route de la Scie", "17", "1871", "Choëx",
               "Tél. 024 555 11 22", "CHE-777.888.999 TVA")
AGENCE_WEB = F("Atelier Pixelsapin Sàrl", "Rue de Bourg", "29", "1003", "Lausanne",
               "hello@pixelsapin.example", "CHE-888.999.111 TVA")
CUISINE = F("InoxAlp Équipements SA", "Rue du Simplon", "120", "1920", "Martigny",
            "Tél. 027 555 33 44", "CHE-999.111.222 TVA")
ASSOCIATION = F("Association hôtelière de la Vallée", "Case postale", "12", "1874", "Champéry",
                "secretariat@ahv-vallee.example")
TOUROP = F("Voyages Edelweiss Tours GmbH", "Bahnhofstrasse", "8", "3800", "Interlaken",
           "groups@edelweiss-tours.example")
BOUCHERIE = F("Boucherie Chevalley-Rouiller", "Rue de l'Église", "9", "1870", "Monthey",
              "Tél. 024 555 44 55", "CHE-123.456.789 TVA")
CHAUFFAGE = F("Thermo-Chablais SA", "Route industrielle", "31", "1860", "Aigle",
              "Tél. 024 555 66 77", "CHE-234.567.891 TVA")
NETTOYAGE = F("Clair-Vitrage Nettoyage Sàrl", "Avenue de l'Europe", "4", "1870", "Monthey",
              "Tél. 024 555 88 99", "CHE-345.678.912 TVA")
JARDIN = F("Les Jardins du Mont Sàrl", "Chemin du Torrent", "6", "1873", "Val-d'Illiez",
           "Tél. 024 555 12 34", "CHE-456.789.123 TVA")
IMPRIMERIE = F("Imprimerie du Rhône SA", "Rue des Artisans", "15", "1950", "Sion",
               "devis@imprimerie-rhone.example", "CHE-567.891.234 TVA")
SPA = F("AquaZen Wellness Technik AG", "Industriestrasse", "44", "3600", "Thun",
        "offerten@aquazen.example", "CHE-678.912.345 TVA")
FLEURISTE = F("Fleurs des Cimes", "Rue du Village", "18", "1874", "Champéry",
              "Tél. 024 555 21 43", "CHE-789.123.456 TVA")
TRANSPORT = F("Navettes Portes-du-Soleil Sàrl", "Route de la Télécabine", "2", "1874", "Champéry",
              "Tél. 024 555 65 87", "CHE-891.234.567 TVA")
CLIENT = F("Famille Studer", "Lindenweg", "7", "8400", "Winterthur")


# --------------------------------------------------------------------------
# Documents individuels (doc_09 à doc_20, à la suite des 8 PDF fournis)
# --------------------------------------------------------------------------

l09 = [L("Raclette du Valais AOP, meule", 6, 92.40, 2.6, "pce"),
       L("Tomme de montagne", 4.5, 28.00, 2.6, "kg"),
       L("Beurre de chalet", 10, 6.80, 2.6, "pce"),
       L("Livraison Champéry", 1, 25.00, 8.1)]
l10 = [L("Draps lavés et repassés", 420, 2.90, unite="pce"),
       L("Housses de couette", 210, 4.20, unite="pce"),
       L("Linge éponge (kg)", 180, 3.50, unite="kg"),
       L("Peignoirs spa", 60, 5.50, unite="pce")]
l11 = [L("Remplacement tableau électrique cuisine", 1, 680.00),
       L("Main d'oeuvre électricien", 6, 95.00, unite="h"),
       L("Petit matériel", 1, 32.50)]
QR11 = ttc(l11) - 18  # 1'386.40 -> 1'368.40 (deux chiffres inversés)
l12 = [L("Fendant, Coteau d'Or 2025, 75 cl", 60, 14.50, unite="bt"),
       L("Pinot noir, Coteau d'Or 2024, 75 cl", 48, 18.90, unite="bt"),
       L("Humagne rouge 2024, 75 cl", 24, 24.00, unite="bt")]
l13 = [L("Abonnement ResaNuage Pro, janvier-décembre 2027", 12, 189.00, unite="mois"),
       L("Module channel manager", 12, 45.00, unite="mois"),
       L("Formation du personnel (demi-journée)", 1, 450.00)]
l14 = [L("Huile d'olive extra vierge 5 l", 4, 54.00, 2.6),
       L("Confitures artisanales, assortiment", 24, 7.90, 2.6),
       L("Coffrets cadeaux (emballage)", 20, 12.50, 8.1),
       L("Thés en vrac, 500 g", 6, 19.80, 2.6)]
l19 = [L("Draps lavés et repassés", 380, 2.90, unite="pce"),
       L("Linge éponge (kg)", 150, 3.50, unite="kg")]

INDIVIDUELS = {
    "doc_09": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": FROMAGERIE,
        "numero": "FDB-2026-1184", "date": "02.12.2026", "echeance": "01.01.2027",
        "lignes": l09,
        "qr": {"iban": iban_ch("30808", "001184220"), "montant": ttc(l09), "type_ref": "QRR",
               "reference": reference_qrr("2100000000000000201184"),
               "message": "Facture FDB-2026-1184"},
        "statut_attendu": "ok", "pourquoi": "Montant du QR = total TTC ; deux taux de TVA (2.6 % et 8.1 %).",
    },
    "doc_10": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": BLANCHISSERIE,
        "numero": "2026/11-087", "date": "30.11.2026", "echeance": "30.12.2026",
        "infos": [("Période", "1 au 30 novembre 2026")],
        "lignes": l10,
        "qr": {"iban": iban_ch("00767", "0088220010"), "montant": ttc(l10), "type_ref": "SCOR",
               "reference": reference_scor("202611087"), "message": "Linge novembre 2026"},
        "statut_attendu": "ok", "pourquoi": "Référence créancier RF (SCOR) au lieu d'une référence QR.",
    },
    "doc_11": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": ELECTRICIEN,
        "numero": "E-4471", "date": "05.12.2026", "echeance": "04.01.2027",
        "lignes": l11,
        "qr": {"iban": iban_ch("30123", "000447100"), "montant": QR11, "type_ref": "QRR",
               "reference": reference_qrr("4471000000000000000044711"),
               "message": "Facture E-4471"},
        "statut_attendu": "à vérifier",
        "pourquoi": f"Le QR indique {fmt(QR11)} mais le total TTC est {fmt(ttc(l11))} : chiffres inversés.",
    },
    "doc_12": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": CAVE,
        "numero": "CCO-26-0932", "date": "08.12.2026", "echeance": "07.01.2027",
        "lignes": l12,
        "qr": {"iban": iban_ch("00235", "0C0932000"), "montant": None, "type_ref": "NON",
               "message": "Facture CCO-26-0932"},
        "statut_attendu": "à vérifier",
        "pourquoi": "Le QR ne contient ni montant ni référence : impossible de comparer au total.",
    },
    "doc_13": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": LOGICIEL,
        "numero": "RN-000781", "date": "10.12.2026", "echeance": "09.01.2027",
        "lignes": l13,
        "imprime": {"ttc": ttc(l13) + 100},
        "qr": {"iban": iban_ch("30456", "000781000"), "montant": ttc(l13) + 100, "type_ref": "QRR",
               "reference": reference_qrr("78100000000000000000781"), "message": "RN-000781"},
        "statut_attendu": "à vérifier",
        "pourquoi": f"HT + TVA = {fmt(ttc(l13))}, mais le total TTC imprimé (et le QR) vaut "
                    f"{fmt(ttc(l13) + 100)} : erreur de calcul.",
    },
    "doc_14": {
        "type": "facture", "tri_attendu": "facture", "fournisseur": EPICERIE,
        "numero": "VG-2026-311", "date": "11.12.2026", "echeance": "10.01.2027",
        "lignes": l14,
        "notes": ["Merci de votre confiance et belles fêtes de fin d'année !"],
        "qr": {"iban": iban_ch("30765", "000311000"), "montant": ttc(l14), "type_ref": "QRR",
               "reference": reference_qrr("2026311000000000000000311"),
               "message": "VG-2026-311"},
        "statut_attendu": "ok", "pourquoi": "Facture correcte, plusieurs taux de TVA.",
    },
    "doc_15": {
        "type": "offre", "tri_attendu": "offre", "fournisseur": MENUISERIE,
        "titre": "Offre", "numero": "O-26-145", "date": "28.11.2026",
        "objet": "Rénovation du mobilier des chambres 201 à 206",
        "validite": "28.12.2026", "validite_texte": "30 jours (jusqu'au 28.12.2026)",
        "lignes": [L("Tête de lit en mélèze massif", 6, 690.00, unite="pce"),
                   L("Table de chevet sur mesure", 12, 245.00, unite="pce"),
                   L("Penderie avec portes coulissantes", 6, 1180.00, unite="pce"),
                   L("Pose et montage", 32, 78.00, unite="h")],
        "notes": ["Délai de livraison : 6 semaines après confirmation.",
                  "Acompte de 30 % à la commande."],
        "statut_attendu": "ok", "pourquoi": "Offre complète.",
    },
    "doc_16": {
        "type": "offre", "tri_attendu": "offre", "fournisseur": AGENCE_WEB,
        "titre": "Devis", "numero": "PX-0412", "date": "03.12.2026",
        "objet": "Refonte du site internet et réservation en ligne",
        "validite": "31.01.2027", "validite_texte": "jusqu'au 31.01.2027",
        "lignes": [L("Atelier de cadrage", 1, 1200.00),
                   L("Maquettes (6 pages types)", 6, 480.00, unite="page"),
                   L("Intégration et développement", 54, 125.00, unite="h"),
                   L("Connexion au moteur de réservation", 1, 1650.00),
                   L("Hébergement, première année", 1, 360.00)],
        "statut_attendu": "ok", "pourquoi": "Devis complet ; le mot « Devis » remplace « Offre ».",
    },
    "doc_17": {
        "type": "offre", "tri_attendu": "offre", "fournisseur": CUISINE,
        "titre": "Proposition commerciale", "numero": "IA-26-2290", "date": "07.12.2026",
        "objet": "Renouvellement des équipements de la cuisine",
        "validite": None, "validite_texte": "non précisée",
        "lignes": [L("Four mixte 10 niveaux GN 1/1", 1, 14800.00, unite="pce"),
                   L("Cellule de refroidissement rapide", 1, 6900.00, unite="pce"),
                   L("Plan de travail inox 2 m", 3, 1150.00, unite="pce"),
                   L("Installation et mise en service", 1, 1800.00),
                   L("Remise de fidélité 5 %", 1, -1312.50)],
        "statut_attendu": "à vérifier",
        "pourquoi": "Validité absente ; une ligne de remise négative.",
    },
    "doc_18": {
        "type": "autre", "tri_attendu": "à trier à la main", "fournisseur": ASSOCIATION,
        "date": "01.12.2026", "lieu": "Champéry", "a_l_attention": "Direction",
        "objet": "Assemblée générale et taxe de séjour 2027",
        "corps": [["Madame, Monsieur,"],
                  ["Nous avons le plaisir de vous convier à l'assemblée générale de notre",
                   "association, le jeudi 21 janvier 2027 à 18 h 00 à la salle polyvalente."],
                  ["Nous vous rappelons également que la taxe de séjour passera à CHF 3.20",
                   "par nuitée et par adulte dès le 1er janvier 2027. Aucune somme n'est due",
                   "à ce jour : un décompte vous parviendra séparément."],
                  ["Avec nos meilleures salutations,", "", "Le comité"]],
        "statut_attendu": "ok", "pourquoi": "Courrier d'information, ni facture ni offre.",
    },
    "doc_19": {
        "type": "autre", "tri_attendu": "à trier à la main", "fournisseur": BLANCHISSERIE,
        "date": "09.12.2026", "lieu": "Monthey",
        "objet": "Rappel : facture 2026/10-071 du 31.10.2026",
        "corps": [["Madame, Monsieur,"],
                  ["Sauf erreur de notre part, la facture 2026/10-071 d'un montant de",
                   f"CHF {fmt(ttc(l19))} n'a pas encore été réglée.",
                   "Nous vous prions de bien vouloir effectuer le paiement d'ici au 23.12.2026",
                   "au moyen du bulletin ci-dessous. Si le paiement a déjà été fait, merci",
                   "de ne pas tenir compte de ce rappel."],
                  ["Avec nos salutations distinguées,", "Service comptabilité"]],
        "qr": {"iban": iban_ch("00767", "0088220010"), "montant": ttc(l19), "type_ref": "SCOR",
               "reference": reference_scor("202610071"), "message": "Rappel facture 2026/10-071"},
        "statut_attendu": "à vérifier",
        "pourquoi": "Rappel avec QR : ce n'est pas une nouvelle facture (risque de doublon). Cas ambigu.",
    },
    "doc_20": {
        "type": "autre", "tri_attendu": "à trier à la main", "fournisseur": TOUROP,
        "date": "12.12.2026", "lieu": "Interlaken", "a_l_attention": "Réception",
        "objet": "Confirmation de réservation de groupe EDW-7781",
        "corps": [["Bonjour,"],
                  ["Nous confirmons la réservation de 14 chambres doubles du 06.02.2027",
                   "au 09.02.2027 (3 nuits) pour notre groupe « Ski & Fondue »."],
                  ["Prix convenu : CHF 210.00 par chambre et par nuit, petit-déjeuner inclus,",
                   "soit CHF 8'820.00. Notre bon d'échange suivra, la facture sera établie",
                   "par votre établissement."],
                  ["Meilleures salutations,", "Équipe Groupes"]],
        "statut_attendu": "ok",
        "pourquoi": "Contient des prix mais ce n'est ni une facture reçue ni une offre d'un fournisseur.",
    },
}


# --------------------------------------------------------------------------
# Lots : plusieurs documents dans un seul PDF
# --------------------------------------------------------------------------

la1 = [L("Filet de boeuf suisse", 8.4, 89.00, 2.6, "kg"),
       L("Saucisses aux choux IGP", 30, 6.20, 2.6, "pce"),
       L("Viande séchée du Valais IGP", 3.2, 72.00, 2.6, "kg"),
       L("Jambon cru, tranché", 4, 46.00, 2.6, "kg")]
la2 = [L(f"Entretien annuel chaudière, bâtiment {b}", 1, 420.00) for b in ("A", "B")] + \
      [L(f"Remplacement vanne thermostatique, chambre {n}", 1, 118.00) for n in range(101, 125)] + \
      [L("Déplacement", 2, 65.00)]
la3 = [L("Nettoyage vitres façade sud", 1, 980.00),
       L("Nettoyage vitres véranda et restaurant", 1, 640.00),
       L("Nacelle (location à la journée)", 1, 350.00)]

lb1 = [L("Taille des haies et arbustes", 16, 72.00, unite="h"),
       L("Plantation massifs d'été", 1, 1850.00),
       L("Copeaux de mélèze (m3)", 6, 95.00, unite="m3")]
lb2 = [L("Cartes de menu, papier recyclé A4", 300, 2.40, unite="pce"),
       L("Dépliants hôtel, 3 volets", 2000, 0.38, unite="pce"),
       L("Cartes-clés personnalisées", 500, 1.10, unite="pce")]
lb3 = [L("Sauna finlandais 6 places", 1, 18500.00, unite="pce"),
       L("Bain de vapeur, générateur 9 kW", 1, 9800.00, unite="pce"),
       L("Douche à expérience", 2, 3400.00, unite="pce"),
       L("Montage et mise en service", 1, 4200.00)]

lc1 = [L("Décoration florale réception (décembre)", 1, 380.00),
       L("Centres de table, réveillon", 18, 24.00, unite="pce")]
lc3 = [L("Navette gare d'Aigle - hôtel (aller)", 14, 38.00, unite="pers."),
       L("Navette hôtel - gare d'Aigle (retour)", 14, 38.00, unite="pers."),
       L("Transferts quotidiens vers la télécabine", 3, 120.00, unite="jour")]

LOTS = {
    "lot_A_factures": [
        {"type": "facture", "tri_attendu": "facture", "fournisseur": BOUCHERIE,
         "numero": "BCR-55210", "date": "01.12.2026", "echeance": "31.12.2026", "lignes": la1,
         "qr": {"iban": iban_ch("30808", "000552100"), "montant": ttc(la1), "type_ref": "QRR",
                "reference": reference_qrr("5521000000000000000055210"), "message": "BCR-55210"},
         "statut_attendu": "ok", "pourquoi": "Facture correcte."},
        {"type": "facture", "tri_attendu": "facture", "fournisseur": CHAUFFAGE,
         "numero": "TC-2026-0457", "date": "04.12.2026", "echeance": "03.01.2027", "lignes": la2,
         "intro": "Travaux selon bon d'intervention du 25.11.2026.",
         "qr": {"iban": iban_ch("30222", "000457000"), "montant": ttc(la2), "type_ref": "QRR",
                "reference": reference_qrr("2026045700000000000000457"),
                "message": "TC-2026-0457"},
         "statut_attendu": "ok", "pourquoi": "Facture sur deux pages : le QR est sur la 2e page."},
        {"type": "facture", "tri_attendu": "facture", "fournisseur": NETTOYAGE,
         "numero": "CV-1203", "date": "12.12.2026", "echeance": "11.01.2027", "lignes": la3,
         "notes": [f"Paiement sur notre compte IBAN {groupe4(iban_ch('00799', '0012030077'))}."],
         "qr": {"iban": iban_ch("30999", "000120300"), "montant": ttc(la3), "type_ref": "QRR",
                "reference": reference_qrr("1203000000000000000001203"), "message": "CV-1203"},
         "statut_attendu": "à vérifier",
         "pourquoi": "L'IBAN écrit dans le texte n'est pas celui du QR."},
    ],
    "lot_B_offres": [
        {"type": "offre", "tri_attendu": "offre", "fournisseur": JARDIN, "titre": "Offre",
         "numero": "JM-27-003", "date": "14.12.2026", "objet": "Entretien des extérieurs, saison 2027",
         "validite": "31.03.2027", "validite_texte": "jusqu'au 31.03.2027", "lignes": lb1,
         "statut_attendu": "ok", "pourquoi": "Offre complète."},
        {"type": "offre", "tri_attendu": "offre", "fournisseur": IMPRIMERIE, "titre": "Devis",
         "numero": "D-88412", "date": "15.12.2026", "objet": "Imprimés pour la saison d'hiver",
         "validite": "14.01.2027", "validite_texte": "30 jours (jusqu'au 14.01.2027)", "lignes": lb2,
         "statut_attendu": "ok", "pourquoi": "Devis complet."},
        {"type": "offre", "tri_attendu": "offre", "fournisseur": SPA, "titre": "Offre",
         "numero": "AZ-2026-118", "date": "16.12.2026", "objet": "Création d'un espace bien-être",
         "validite": "15.02.2027", "validite_texte": "60 jours (jusqu'au 15.02.2027)", "lignes": lb3,
         "notes": ["Prix départ usine Thun, transport non compris."],
         "statut_attendu": "ok", "pourquoi": "Offre complète, fournisseur alémanique."},
    ],
    "lot_C_mixte": [
        {"type": "facture", "tri_attendu": "facture", "fournisseur": FLEURISTE,
         "numero": "FC-26-219", "date": "15.12.2026", "echeance": "14.01.2027", "lignes": lc1,
         "qr": {"iban": iban_ch("30654", "000219000"), "montant": ttc(lc1), "type_ref": "QRR",
                "reference": reference_qrr("2621900000000000000000219"), "message": "FC-26-219"},
         "statut_attendu": "ok", "pourquoi": "Facture correcte."},
        {"type": "autre", "tri_attendu": "à trier à la main", "fournisseur": CLIENT,
         "date": "10.12.2026", "lieu": "Winterthur", "a_l_attention": "Direction",
         "objet": "Merci pour notre séjour",
         "corps": [["Chère équipe des Mélèzes,"],
                   ["Nous tenions à vous remercier pour la semaine passée chez vous.",
                    "La fondue du mercredi restera un grand souvenir pour les enfants."],
                   ["Nous avons déjà noté de revenir en février prochain."],
                   ["Avec nos chaleureuses salutations,", "Anna et Marc Studer"]],
         "statut_attendu": "ok", "pourquoi": "Lettre d'un client."},
        {"type": "offre", "tri_attendu": "offre", "fournisseur": TRANSPORT, "titre": "Offre",
         "numero": "NPS-0087", "date": "16.12.2026", "objet": "Transferts groupe Edelweiss, février 2027",
         "validite": "31.12.2026", "validite_texte": "jusqu'au 31.12.2026", "lignes": lc3,
         "statut_attendu": "ok", "pourquoi": "Offre complète."},
        {"type": "facture", "tri_attendu": "facture", "fournisseur": EPICERIE,
         "numero": "VG-2026-318", "date": "17.12.2026", "echeance": "16.01.2027",
         "lignes": [L("Panettone artisanal", 12, 18.50, 2.6), L("Paniers garnis", 6, 45.00, 2.6)],
         "statut_attendu": "à vérifier",
         "pourquoi": "Facture sans QR-facture : rien à comparer, paiement à saisir à la main."},
    ],
}

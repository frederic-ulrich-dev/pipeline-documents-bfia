const accueil = "Réception"
const local = "Python"

function tache(nom, acteur, avant, apres, geste, source = "") {
  const role = acteur === accueil ? "humaine" : ["Decisions", "Responses"].includes(acteur) ? "ia" : "automatique"
  return { nom, acteur, avant, apres, geste, source, role }
}

function choix(question, branches) {
  return { question, branches }
}

const importation = tache("Importer les pièces", accueil, "PDF ou archive ZIP", "Pièces en attente",
  "Déposer les pièces lance leur inventaire. Le navigateur enregistre les PDF et les fiches dans IndexedDB. Il peut les retrouver après actualisation du même onglet, sans relancer le modèle.",
  "interface/session.js · importer()")
const lancer = tache("Lancer le lot", accueil, "PDF importés et clé personnelle", "Traitement des pièces en attente",
  "Choisissez combien de pièces traiter, puis lancez le lot. Le navigateur envoie une requête par PDF et traite jusqu’à deux pièces en parallèle. La réception peut poursuivre son travail en laissant l’onglet ouvert.",
  "interface/session.js · demander() → traiter()")
const classer = tache("Identifier la pièce", accueil, "Courrier reçu", "Facture, offre ou autre",
  "La réception lit le titre et l’objet du courrier. Elle peut demander une précision avant de choisir une catégorie.")
const saisir = tache("Recopier les données", accueil, "Document identifié", "Fiche de travail",
  "La réception recopie les champs nécessaires et vérifie chaque ligne de l’offre ou les montants de la facture.")
const revue = tache("Vérifier la saisie", accueil, "Fiche et original", "Résultat de la relecture",
  "La réception compare les champs au document d’origine et les données de paiement au total de la facture.")
const manuel = tache("Confirmer le type", accueil, "Fiche « À trier à la main »", "Type confirmé",
  "Seule cette pièce attend votre choix. Le lot continue avec les suivantes. Sélectionnez Facture, Offre ou Autre puis validez. Le navigateur renvoie le PDF avec le type confirmé, sans nouvel appel de tri.",
  "interface/fiche.js · afficherManuel() → pipeline.py · traiter()")
const qr = tache("Décoder le QR", local, "Pages du PDF", "IBAN, montant, devise et référence",
  "pypdfium2 rend la page et zxing-cpp lit le QR à chaque inventaire, à l’import puis au traitement. Sur le 04, le QR est lisible et le montant manque.",
  "reperage.py · reperer_codes() → lecture.py · codes_qr()")
const trier = tache("Trier si nécessaire", "Decisions", "Texte extrait sur l’ordinateur", "Type et score de confiance",
  "Python transmet le texte à GPT-6 Luna lorsque la pièce contient du texte et que son type reste à déterminer. Si le texte est absent ou le type incertain, la réception peut choisir le type dans la fiche.",
  "modele.py · trier() → POST /v1/decisions · choice")
const extraire = tache("Extraire et expliquer", "Responses", "Pièce classée", "Données et extraits par page",
  "Responses reçoit le PDF complet de chaque pièce classée. Python rattache les explications aux passages retrouvés dans la bonne page.",
  "pipeline.py · traiter() → modele.py · extraire() → POST /v1/responses")
const srcExtraction = "modele.py · extraire() → POST /v1/responses · input_file"
const facture = tache("Lire la facture", "Responses", "PDF original et schéma de facture", "Fournisseur, date, numéro, HT, TVA et TTC",
  "GPT-6 Luna reçoit le PDF avec la consigne de relever le TTC imprimé sans recalculer ni utiliser le bulletin de paiement. Le résultat du décodeur QR reste séparé.",
  srcExtraction)
const offre = tache("Lire l’offre", "Responses", "PDF original et schéma d’offre", "Fournisseur, date, validité et lignes",
  "Pour chaque ligne, le modèle doit relever désignation, quantité et prix. La validité absente ou une ligne incomplète demandent une vérification.",
  srcExtraction)
const courrier = tache("Lire le courrier", "Responses", "Courrier et schéma", "Objet, démarche et délai",
  "Le modèle identifie l’objet du courrier et les actions demandées. Sur le 08, il faut distinguer l’inscription de la cotisation future.",
  srcExtraction)
const verifier = tache("Contrôler la fiche", local, "Type et données relevées", "Statut et motifs éventuels",
  "Python compare le destinataire à l’établissement et exige le même montant sur le QR et la facture. Il tolère 0.02 CHF d’arrondi sur HT + TVA. Le lecteur contrôle les lignes et vérifie que les extraits du courrier correspondent au PDF.",
  "controle.py · controler() → analyse.py · preparer()")
const demanderApercu = tache("Explorer le PDF", accueil, "Page du PDF et zones repérées", "Explication à côté de la page",
  "Le serveur rend la page à la demande. Le navigateur affiche les résultats déjà préparés au survol. Cliquez pour garder un détail visible. Filtrez « Non analysée » ou « À confirmer » pour repérer les passages à reprendre.",
  "interface/lecteur.js · ouvrirPage() → POST /api/page")
const apercu = tache("Inventorier les pages", "Logiciel", "PDF importé", "Texte, emplacements et QR éventuel",
  "Dès l’import, pypdfium2 extrait le texte et dessine les pages. zxing-cpp lit les QR. Python associe les zones à leur position et prépare les contrôles de la fiche, sans clé.",
  "POST /api/apercu → reperage.py · inventorier()")
const verifierLocal = tache("Contrôler à partir du PDF", local, "Zones repérées et QR", "Destinataire, montants et alertes",
  "Python confronte l’adresse de facturation à celle de l’établissement. Il rapproche les montants lisibles avec le QR. La réception relit les écarts et les passages ambigus.",
  "analyse.py · preparer() → destinataire.py et bulletin.py")
const couverture = tache("Calculer la couverture", local, "Inventaire et résultats", "Décompte des cinq états",
  "Une zone contrôlée, descriptive ou avec une anomalie expliquée compte comme analysée. Les zones à confirmer et non analysées restent à examiner. Une page illisible ou tronquée rend le pourcentage indéterminé.",
  "analyse.py · preparer() → couverture.py · mesurer()")
const mesurer = tache("Compter les appels", local, "Usage transmis par le modèle", "Jetons, durée et coût si le tarif est renseigné",
  "Le compteur enregistre chaque appel de tri ou d’extraction dans SQLite, y compris s’il échoue. Le tableau de consommation regroupe les mesures par modèle et par étape. L’import, le rendu d’une page et le survol restent locaux.",
  "consommation.py · Mesure → GET /api/consommation")
const preparer = tache("Préparer le PDF", "Navigateur", "Un fichier ou une archive", "Un document par requête",
  "Un PDF est conservé dans l’onglet. Pour un ZIP, le serveur local renvoie chaque PDF séparément. Rien ne part chez OpenAI lors de cet import.",
  "interface/session.js · importer() → POST /api/lot → lot.py · ouvrir_lot()")
const envoyer = tache("Envoyer au serveur", "Navigateur", "PDF sélectionné", "Requête sur localhost",
  "Le navigateur envoie le PDF et, le cas échéant, le type confirmé. Il transmet la clé si vous l’avez collée pour cette séance. Le serveur peut aussi lire la clé enregistrée, puis refait l’inventaire du PDF avant le tri.",
  "POST /api/traiter → serveur.py · envoyer_document() → app.py · travailler()")
const format = tache("Valider le JSON", "modele.py", "Réponse structurée", "Champs conformes au schéma",
  "Le PDF est encodé en base64 dans input_file. Le paramètre json_schema impose les champs. La fonction vérifie la structure de la réponse avant de rendre les données au programme.",
  "modele.py · lire_sortie() → conforme()")
const afficher = tache("Afficher la fiche", "Navigateur", "Fiche renvoyée par le serveur", "Une ligne et ses détails",
  "Le tableau indique la couverture à côté de chaque pièce. La fiche conserve les alertes et permet de retrouver leur emplacement sur le PDF. La réception vérifie les exceptions avant de décider.",
  "interface/session.js → interface/fiche.js · afficherFiche()")
const lirePdf = tache("Ouvrir le PDF", accueil, "Pièce reçue", "Texte lu à l’écran",
  "La réception ouvre le PDF et repère les informations utiles sur les pages.")
const consulter = tache("Vérifier le type", accueil, "Pièce ambiguë", "Type confirmé",
  "La réception consulte le PDF complet. Elle reprend le parcours au choix du type une fois le doute levé.")
const scanner = tache("Lire le QR", accueil, "Bulletin de paiement", "Montant, IBAN, référence",
  "La réception utilise un lecteur indépendant et reporte les données à la main. Si le montant manque, elle le signale.")
const saisirFacture = tache("Saisir la facture", accueil, "Corps de la facture", facture.apres,
  "La réception recopie le TTC imprimé sur la facture, même si le montant figurant sur le bulletin est différent.")
const saisirOffre = tache("Saisir l’offre", accueil, "PDF de l’offre", offre.apres,
  "La réception relève le fournisseur, la date et la validité. Elle saisit la désignation, la quantité et le prix de chaque ligne.")
const noter = tache("Noter le courrier", accueil, "Pièce classée « Autre »", "Nom et type",
  "La réception inscrit les deux champs de base pour garder une trace du courrier.")
const inscrire = tache("Compléter le tableau", accueil, "Document, champs et statut", "Une fiche au tableau",
  "La réception recopie le résultat des contrôles et signale les écarts au responsable.")
const saisirType = tache("Choisir le type", accueil, "Texte extrait", "Type choisi ou incertain",
  "La réception lit le texte préparé par le logiciel. En cas de doute, elle revient au PDF original.")
const controleManuel = tache("Contrôler la fiche", accueil, "Champs recopiés et original", "Résultat des contrôles",
  "La réception compare les montants au centime, vérifie HT et TVA, ou relit les lignes de l’offre. Elle note les informations manquantes.")
const inventaireLocal = tache("Préparer la fiche locale", "Logiciel", "PDF ou lot de pièces", "Zones, contrôles et couverture",
  "Dès l’import, le logiciel regroupe le texte par zone, repère le QR et calcule les premiers contrôles et la couverture. Les éléments à examiner sont visibles avant de lancer le traitement.",
  "interface/session.js · lire() → POST /api/apercu")
const attenteType = tache("Attendre la confirmation", accueil, "Type incertain ou texte absent", "Pièce à trier à la main",
  "La fiche est disponible en lecture locale. Si la réception confirme le type, un nouveau traitement reprend directement à l’extraction.",
  "interface/fiche.js · afficherManuel()")

function enrichir(etapes) {
  return choix("Enrichir avec le modèle ?", { Non: [demanderApercu], Oui: etapes })
}

function apresTri(oui) {
  return choix("Type exploitable ?", { Oui: oui, Non: [attenteType] })
}

function metier(version, contexte, simple) {
  const a = version === "manuel"
  const c = version === "assiste"
  const acteur = a ? accueil : "Logiciel"
  const reperes = {}
  function definir(numero, contenu) {
    reperes[numero] = { ...contenu, numero }
    return reperes[numero]
  }
  function question(numero, nom, oui, non) {
    return definir(numero, { ...choix(nom, { Oui: oui, Non: non }), acteur, role: a ? "humaine" : "automatique" })
  }
  const depart = definir(1, { nom: "PDF reçu" })
  const texte = definir(2, a ? lirePdf : inventaireLocal)
  const tri = definir(3, a ? classer : c ? trier : saisirType)
  const doute = question(4, "Type certain ?", [], [definir(5, c ? manuel : consulter)])
  const autre = definir(8, c ? courrier : noter)
  const devis = definir(9, c ? offre : saisirOffre)
  const paiement = definir(10, a ? scanner : qr)
  const entete = definir(11, c ? facture : saisirFacture)
  const estOffre = question(7, "Offre ?", [devis], [autre])
  const estFacture = question(6, "Facture ?", [paiement, entete], [estOffre])
  const controle = definir(12, a ? controleManuel : c ? verifier : verifierLocal)
  const alerte = definir(14, tache("À vérifier", acteur, "Écart ou donnée absente", "Statut et motif",
    "Le motif accompagne la fiche. La réception consulte le document et peut contacter le fournisseur avant toute décision."))
  const ok = definir(15, tache("OK", acteur, "Contrôles satisfaits", "Statut OK",
    "Les contrôles prévus sont passés. Toute décision de paiement reste humaine."))
  const bilan = question(13, "Contrôles satisfaits ?", [ok], [alerte])
  const tableau = definir(16, a ? inscrire : c ? afficher : tache("Inscrire la fiche", acteur,
    "Champs saisis et statut", "Une ligne par PDF", "Le logiciel rassemble les champs et le résultat du contrôle dans le tableau."))
  const fin = definir(17, { nom: "Fiche au tableau", suite: "Une par PDF" })
  return {
    debut: a ? "PDF reçu" : "Lot reçu", contexte, simple, depart, fin, reperes,
    detail: [texte, tri, doute, estFacture, controle, bilan, tableau],
  }
}

export const processus = {
  manuel: metier("manuel",
    "Scénario de comparaison. La réception fait chaque opération à la main, avec un lecteur indépendant pour le QR.",
    [classer, saisir, revue]),
  logiciel: metier("logiciel",
    "Dès l’import, le logiciel repère les zones, lit le QR et contrôle les montants et le destinataire. La réception relit les passages que les règles n’ont pas résolus.",
    [inventaireLocal, verifierLocal, couverture, demanderApercu]),
  assiste: metier("assiste",
    "La réception lance le lot en une fois. Le logiciel prépare les fiches, vérifie les valeurs et signale les pièces à reprendre.",
    [inventaireLocal, lancer, trier, extraire, verifier, couverture]),
  technique: {
    contexte: "Suivez le PDF de l’import à la fiche. Le traitement avec le modèle se lance depuis la boîte de réception.",
    debut: "Lot reçu",
    fin: { nom: "Fiche au tableau", suite: "Zones, couverture et alertes" },
    simple: [inventaireLocal, couverture, enrichir([trier, apresTri([extraire, verifier]), mesurer]), afficher],
    detail: [importation, preparer, apercu, verifierLocal, couverture,
      enrichir([lancer, envoyer, trier, apresTri([extraire, format, verifier, couverture]), mesurer]), afficher],
  },
}

export function ecartsDeTemps(...saisies) {
  const [a, b, c] = saisies.map(saisie => {
    const valeur = saisie.trim().replace(",", ".")
    if (!valeur) return null
    if (!/^\d{1,6}(?:\.\d{1,2})?$/.test(valeur)) throw new RangeError("Durée invalide")
    return Math.round(Number(valeur) * 100)
  })
  const gain = (avant, apres) => avant === null || apres === null ? null : (avant - apres) / 100
  return [gain(a, b), gain(b, c), gain(a, c)]
}

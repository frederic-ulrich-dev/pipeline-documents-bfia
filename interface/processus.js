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
  "La liste vit dans cet onglet. Importer une pièce ne lance aucun classement. Actualiser ou fermer la page efface la séance.",
  "interface/session.js · importer()")
const lancer = tache("Lancer le lot", accueil, "PDF importés et clé personnelle", "Traitement des pièces en attente",
  "Sélectionnez les fichiers, puis lancez le lot une seule fois. Le navigateur envoie ensuite les pièces à Python l’une après l’autre. Vous pouvez faire autre chose en laissant l’onglet ouvert.",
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
const garder = tache("Retenir le type", local, "Choix et confiance", "Type exploitable",
  "Le programme retient le type proposé si celui-ci est différent d’« incertain » et si le score atteint 80 %. Nous avons choisi ce seuil pour cette application.",
  "modele.py · SEUIL_TRI")
const types = choix("Type déterminé ?", { Oui: [garder], Non: [manuel] })
const qr = tache("Décoder le QR", local, "Pages du PDF", "IBAN, montant, devise et référence",
  "pypdfium2 transforme la page en image. zxing-cpp lit le QR suisse sur l’ordinateur. Un QR absent ou illisible n’empêche pas l’extraction. Sur le 04, le QR est lisible mais le montant manque.",
  "lecture.py · lire_qr() → decoder_page() → paiement()")
const trier = tache("Identifier la pièce", "Decisions", "Texte extrait sur l’ordinateur", "Type et score de confiance",
  "Python demande à GPT-6 Luna de choisir entre facture, offre, autre et incertain. Le texte du PDF est envoyé sans le nom du fichier. S’il n’y a aucun texte exploitable, cet appel est sauté.",
  "modele.py · trier() → POST /v1/decisions · choice")
const tri = choix("Texte exploitable ?", {
  Oui: [trier],
  Non: [tache("Signaler le texte absent", "pipeline.py", "PDF sans texte lisible", "Type incertain",
    "Par exemple, un scan peut ne contenir qu’une image. Python demande alors un tri manuel sans envoyer de texte à Decisions.",
    "pipeline.py · traiter()")],
})
const extraire = tache("Relever les champs", "Responses", "Facture ou offre", "Données adaptées au type",
  "Pour une facture, Python commence par le QR. Responses reçoit ensuite le PDF des factures et des offres. Pour un autre courrier, la fiche conserve simplement le classement.",
  "pipeline.py · traiter()")
const srcExtraction = "modele.py · extraire() → POST /v1/responses · input_file"
const facture = tache("Lire la facture", "Responses", "PDF original et schéma de facture", "Fournisseur, date, numéro, HT, TVA et TTC",
  "GPT-6 Luna reçoit le PDF avec la consigne de relever le TTC imprimé sans recalculer ni utiliser le bulletin de paiement. Le résultat du décodeur QR reste séparé.",
  srcExtraction)
const offre = tache("Lire l’offre", "Responses", "PDF original et schéma d’offre", "Fournisseur, date, validité et lignes",
  "Pour chaque ligne, le modèle doit relever désignation, quantité et prix. La validité absente ou une ligne incomplète demandent une vérification.",
  srcExtraction)
const courrier = tache("Classer le courrier", local, "Type « Autre »", "Fiche minimale",
  "La pièce conserve son type et son nom. Aucun appel d’extraction ni décodage de QR n’est nécessaire.",
  "pipeline.py · traiter()")
const verifier = tache("Contrôler la fiche", local, "Type et données relevées", "Statut et motifs éventuels",
  "Pour une facture, Python exige le même montant sur le QR et la facture. Il tolère 0.02 CHF d’arrondi sur HT + TVA. Pour une offre, il contrôle la validité renseignée et chaque ligne. Pour un autre courrier, le classement suffit.",
  "controle.py · controler()")
const demanderApercu = tache("Demander un aperçu", accueil, "Pièce sélectionnée", "Demande de lecture locale",
  "Le bouton « Lire localement » montre le texte et le QR avant le traitement. Vous pouvez aussi lancer directement le lot.",
  "interface/session.js · lire()")
const apercu = tache("Lire localement", "app.py", "PDF, sans clé", "Texte et QR éventuel",
  "L’aperçu permet de consulter le texte et le QR sans appeler le modèle. La pièce reste en attente. Vous pouvez ensuite lancer le traitement depuis sa fiche ou avec le lot.",
  "POST /api/apercu → lecture.py · lire_texte() et lire_qr()")
const preparer = tache("Préparer le PDF", "Navigateur", "Un fichier ou une archive", "Un document par requête",
  "Un PDF est conservé dans l’onglet. Pour un ZIP, le serveur local renvoie chaque PDF séparément. Rien ne part chez OpenAI lors de cet import.",
  "interface/session.js · importer() → POST /api/lot → lot.py · ouvrir_lot()")
const envoyer = tache("Envoyer au serveur", "Navigateur", "PDF sélectionné", "Requête sur localhost",
  "Traiter ce PDF envoie les octets à Python avec le nom du fichier, la clé et, en cas de reprise, le type confirmé. Le serveur local vérifie notamment l’origine, le format et les limites.",
  "interface/session.js · requete() → POST /api/traiter → app.py · do_POST()")
const ouvrir = tache("Extraire le texte", "lecture.py", "Octets du PDF", "Document avec nom, PDF et texte",
  "Document.ouvrir() s’appuie sur pypdfium2. Le texte sert au tri et les octets d’origine au QR et à l’extraction.",
  "app.py → lecture.py · Document.ouvrir() → lire_texte()")
const traitement = tache("Traiter la pièce", "pipeline.py", "Document et type éventuel", "Données par type",
  "traiter() appelle le tri si nécessaire, puis la lecture adaptée à la catégorie. Le modèle et les bibliothèques sont appelés séparément.",
  "pipeline.py · traiter(document, modele, type_confirme)")
const format = tache("Valider le JSON", "modele.py", "Réponse structurée", "Champs conformes au schéma",
  "Le PDF est encodé en base64 dans input_file. Le paramètre json_schema impose les champs. La fonction vérifie la structure de la réponse avant de rendre les données au programme.",
  "modele.py · lire_sortie() → conforme()")
const afficher = tache("Afficher la fiche", "Navigateur", "Fiche JSON renvoyée par app.py", "Une ligne et ses détails",
  "L’onglet associe le résultat au fichier, remplit le tableau et indique le motif d’une alerte. Ce statut n’autorise aucun paiement.",
  "app.py · repondre() → interface/session.js → interface/fiche.js · afficherResultat()")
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
const preparerTexte = tache("Extraire le texte", "Logiciel", "PDF reçu", "Texte à l’écran",
  "Le logiciel extrait le texte sans classer la pièce. Dans l’application, « Lire localement » permet d’essayer cette lecture sans clé.")
const controleManuel = tache("Contrôler la fiche", accueil, "Champs recopiés et original", "Résultat des contrôles",
  "La réception compare les montants au centime, vérifie HT et TVA, ou relit les lignes de l’offre. Elle note les informations manquantes.")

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
  const texte = definir(2, a ? lirePdf : c ? ouvrir : preparerTexte)
  const tri = definir(3, a ? classer : c ? trier : saisirType)
  const doute = question(4, "Type certain ?", [], [definir(5, c ? manuel : consulter)])
  const autre = definir(8, a ? noter : c ? courrier : { ...courrier, acteur, source: "" })
  const devis = definir(9, c ? offre : saisirOffre)
  const paiement = definir(10, a ? scanner : qr)
  const entete = definir(11, c ? facture : saisirFacture)
  const estOffre = question(7, "Offre ?", [devis], [autre])
  const estFacture = question(6, "Facture ?", [paiement, entete], [estOffre])
  const controle = definir(12, a ? controleManuel : verifier)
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
    "Scénario de comparaison. Le logiciel lit le texte et le QR puis vérifie la saisie. Le bouton « Lire localement » permet déjà de tester la lecture.",
    [preparerTexte, saisirType, saisir, verifier]),
  assiste: metier("assiste",
    "Dans l’application, la réception lance le lot et reprend les cas incertains. Python lit le QR et contrôle les données.",
    [lancer, trier, extraire, verifier]),
  technique: {
    contexte: "Scénario C, côté technique. Suivez les données du navigateur à Python et aux deux API.",
    debut: "Lot reçu",
    simple: [lancer, envoyer, traitement, verifier],
    detail: [importation, preparer, choix("Aperçu avant traitement ?", {
      Oui: [demanderApercu, apercu], Non: [],
    }), lancer, envoyer, ouvrir, tri, types, choix("Quel type de pièce ?", {
      Facture: [qr, facture, format], Offre: [offre, format], Autre: [courrier],
    }), verifier, afficher],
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

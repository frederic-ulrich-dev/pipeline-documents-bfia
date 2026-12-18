const accueil = "Réception"
const local = "Python"

function tache(nom, acteur, avant, apres, geste, source = "") {
  return { nom, acteur, avant, apres, geste, source, humaine: acteur === accueil }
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
const extraire = tache("Remplir la fiche", "Python et OpenAI", "Pièce classée", "Données adaptées au type",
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
  "Pour une facture, Python vérifie notamment la présence de l’IBAN et de la référence, la devise et les montants. Le 05 a un écart de 21.70 CHF. Pour une offre, il contrôle la présence d’une validité et le contenu de chaque ligne.",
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
const branche = technique => choix("Quel type de pièce ?", {
  Facture: technique ? [qr, facture, format] : [qr, facture],
  Offre: technique ? [offre, format] : [offre],
  Autre: [courrier],
})
const humain = choix("Quel type de pièce ?", {
  Facture: [
    tache("Lire les montants", accueil, "Corps de facture", "HT, TVA et TTC", "Recopier aussi le fournisseur, la date et le numéro de facture."),
    tache("Comparer au QR", accueil, "Montant du QR et total", "Écart éventuel", "Lire le bulletin avec un lecteur de QR et vérifier le montant et les références sans ordonner de paiement."),
  ],
  Offre: [tache("Saisir les lignes", accueil, "Offre", "Date, validité et détail des prix", "Relever le fournisseur, puis la désignation, la quantité et le prix de chaque ligne.")],
  Autre: [tache("Noter l’objet", accueil, "Autre courrier", "Référence de classement", "Identifier le destinataire dans l’hôtel et le motif du courrier.")],
})

export const processus = {
  manuel: {
    contexte: "Hors de l’application, la réception répète ces gestes pour chaque PDF.",
    debut: "PDF reçu",
    simple: [classer, saisir, revue],
    detail: [tache("Ouvrir le document", accueil, "PDF reçu", "Document lisible", "Ouvrir le PDF et s’assurer que toutes les pages sont présentes."),
      classer, humain, revue],
  },
  assiste: {
    contexte: "Après le lancement, la réception intervient si le type est incertain ou si un contrôle échoue.",
    debut: "Lot reçu",
    simple: [lancer, trier, extraire, verifier],
    detail: [importation, lancer, ouvrir, tri, types, branche(false), verifier, afficher],
  },
  technique: {
    contexte: "Le navigateur et Python traitent chaque PDF sans ressaisie. Un doute sur le type demande votre avis.",
    debut: "Lot reçu",
    simple: [lancer, envoyer, traitement, verifier],
    detail: [importation, preparer, choix("Aperçu avant traitement ?", {
      Oui: [demanderApercu, apercu],
      Non: [],
    }), lancer, envoyer, ouvrir, tri, types, branche(true), verifier, afficher],
  },
}

# Traitement des documents

## 19 décembre 2026 · Intégration de la présentation et du lecteur

La PR #32 a intégré le lecteur de la PR #23 sur la branche principale. La présentation, la fiche technique C et le plein écran complètent cette version. Les deux serveurs partagent la préparation des pages et des contrôles, tout en conservant le suivi des appels au modèle et le traitement de deux pièces en parallèle.

« Explorer le PDF » prépare les zones manquantes des anciennes séances au premier clic, sans clé. Une nouvelle alerte locale apparaît dans la fiche et le filtre « À vérifier », même si l’ancienne fiche indiquait « OK ». Les deux serveurs autorisent 200 aperçus par minute, gardent la limite de 30 traitements par minute et le navigateur réessaie en cas de saturation.

Les tests ont couvert les huit PDF fictifs, la reprise après refus temporaire, une ancienne fiche, deux traitements simultanés simulés, le survol du 05 et la restauration de 200 petits PDF de test. Les 11 tests JavaScript et 181 tests Python passent sous Windows. Deux tests de droits Unix sont ignorés. Aucun appel au modèle réel pendant ces vérifications.

## 19 décembre 2026 · Présentation de la réception

Le bouton « Présentation · 2 min » dans « Le parcours » et le lien `/#presentation` ouvrent cinq vues sans clé. La facture 05 illustre le trajet du PDF entre le navigateur, le serveur local et le modèle. Les schémas séparent le texte de tri, le PDF envoyé pour extraction et le montant du QR décodé localement. Le support à projeter hors connexion est dans `docs/Les-Melezes-du-PDF-au-controle.pdf`.

Le contrôle dans Chrome couvre les flèches, la télécommande, les notes, le plein écran, le retour au guide et l’impression des cinq pages. La présentation ne lit aucun document de la séance. Les quatre tests de la présentation passent.

## 19 décembre 2026 · Présentation et reprise de la séance

La première intégration sur le port 8002 réunissait le lecteur et les changements de la branche principale jusqu’à la fusion de la PR #29. La boîte affiche la consommation. Le navigateur enregistre les pièces et les fiches dans IndexedDB, avec un identifiant de séance dans sessionStorage. Une clé collée reste en mémoire et doit être saisie à nouveau après actualisation. Une ancienne page chargée avant cette évolution ne peut pas enregistrer rétroactivement ses pièces.

- Le lien `/#technique-c` ouvre la fiche d’architecture et le schéma détaillé. Le format simplifié passe en vertical lorsque des choix sont imbriqués. La fiche précise le rôle du navigateur, de FastAPI, des bibliothèques PDF et QR, du modèle, des contrôles et du stockage.
- Le plein écran du navigateur est accessible depuis la boîte, le guide et le lecteur, sans installation. La fiche 05 reste sélectionnée au changement d’affichage dans le lecteur.
- Chrome a restauré les huit aperçus après actualisation sans relancer la lecture. La fiche 05 traitée avec une réponse simulée conserve les montants et les informations de consommation. La fin tardive d’une lecture ne réenregistre plus une pièce retirée.
- Contrôles visuels de 320 à 1 366 px, dont la vue du projecteur à 1 366 × 768. Les six tests du guide et 179 tests Python passent. Deux contrôles de droits Unix sont ignorés sous Windows. Les tests de rejet des en-têtes de page évitent d’envoyer un PDF que le serveur refuserait avant de le lire.

## 19 décembre 2026 · Lecteur de documents (#11)

La réception doit pouvoir retrouver sur le document les passages analysés, les contrôles et les éléments restant à examiner. Le travail part de la version 322d98e.

1. Inventorier localement les zones de chaque page, puis mesurer la couverture indépendamment du statut de la fiche.
2. Relier les passages aux contrôles des montants et du destinataire, aux clauses des offres et aux actions demandées par les courriers.
3. Présenter la page et ses explications côte à côte. Préserver la lecture sans clé et le protocole des tests de modèles.
4. Vérifier les huit PDF, les documents incomplets, le clavier, le tactile et la navigation entre les pages.

Le calcul de couverture est vérifié sur plusieurs pages. Une anomalie identifiée compte comme analysée. Un inventaire incomplet rend le pourcentage indéterminé.

### Résultat et vérifications

Le lecteur affiche le rendu original et les zones de texte ou de QR. La lecture locale commence à l’import. Le traitement enrichi tient compte des courriers et rattache les explications à la page source. La fiche et le tableau distinguent la couverture du résultat des contrôles.

- Sur les huit PDF de l’exercice, les cinq QR et les huit destinataires ont été repérés. Le 04 signale un montant absent. Le 05 explique l’écart de 21.70 CHF. Le 06 détaille la déduction de 400 CHF. Le 08 distingue l’inscription et la cotisation future.
- Les 126 tests Python passent sous Linux avec le lot. Sous Windows, 125 passent et le contrôle des droits Unix du coffre échoue comme avant cette branche. Le correctif est suivi dans la PR #24. Les trois tests du guide passent.
- Les parcours navigateur couvrent le survol, le clavier, les filtres, le retour à la bonne pièce, le zoom, plusieurs pages, un scan et une extraction interrompue. Affichage contrôlé de 320 à 1 365 px. Les réponses du modèle sont simulées.
- La PR #25 modifie également l’appel au traitement dans `app.py`. Conserver à l’intégration la mesure de consommation et les paramètres du lecteur. Aucune fusion effectuée.

### Fusion locale pour la présentation

- Le lecteur de la PR #23 est réuni avec le dernier `main` récupéré, qui comprend la mesure de consommation, le correctif Windows et FastAPI. Les deux serveurs réutilisent le même traitement et les mêmes règles de réponse pour l’aperçu, le rendu des pages et l’extraction mesurée.
- Le BPMN du guide suit le PDF de l’import à la fiche. Le parcours local montre les zones et leur couverture. La décision « Enrichir avec le modèle ? » ouvre le tri et l’extraction, puis la mesure des appels.
- Sous Windows, 179 tests Python réussis sur les deux serveurs. Deux contrôles de droits Unix sont ignorés. Les quatre tests du guide et la recette du lecteur et du BPMN sur FastAPI passent. Les tests du modèle utilisent des réponses simulées.
- La version de présentation tourne via `serveur.py --port 8002` dans la branche locale d’intégration.

## 18 décembre 2026

L’hôtel veut classer une série de pièces, retrouver le document original et comprendre les écarts de paiement. La réception choisit les PDF sur son ordinateur et consulte une fiche par document. Le tri manuel doit permettre de poursuivre la lecture sans refaire le classement.

### Plan de travail

1. Écrire les tests des fiches et des contrôles, puis comparer les montants décimaux et expliciter les anomalies.
2. Séparer les opérations locales de lecture du texte et du QR des deux opérations distantes de tri et d’extraction.
3. Relier le traitement d’un document au serveur Python local. Isoler chaque requête et ne conserver aucune clé dans les fichiers.
4. Afficher la liste à gauche et les données de la fiche sélectionnée à droite. Sur téléphone, placer la fiche sous la liste.
5. Vérifier d’abord le 01, puis les huit pièces, le tri manuel et les erreurs. Distinguer les appels simulés des appels réels.

### Décisions

Une fonction Python utilisable sans navigateur permet de réutiliser le même traitement pour les deux bonus. Le navigateur conserve les PDF et les résultats durant la séance. Le programme ne classe jamais selon le nom du fichier. Le modèle reçoit le texte pour le tri, puis le PDF original pour la lecture des factures et des offres. Le contrôle final appartient au programme.

Les bonus sont suivis séparément du parcours principal. Aucun déploiement prévu.

### Avancement

Les huit premiers tests de contrôle passent. La comparaison du montant du QR porte sur le TTC imprimé. Les tests couvrent aussi une différence d’un centime, la distinction entre zéro et un champ vide, les lignes incomplètes et les types sans extraction.

Le texte des huit PDF est lisible. Les cinq QR des factures sont décodés en mémoire. Les documents 04 et 05 présentent respectivement un montant absent et un écart de 21.70 CHF avec le total imprimé. Les trois autres PDF ne contiennent pas de QR-facture.

Le tri et l’extraction sont séparés dans `modele.py`. Un score inférieur à 0,80 envoie la pièce au tri manuel. Ce seuil initial doit être évalué sur les retours réels. Le parcours et les formats de requête sont vérifiés sur des réponses simulées. Le premier groupe de 21 tests passe.

La page permet d’ouvrir des PDF ou le ZIP du cours, d’inspecter le texte et le QR localement, de traiter une pièce ou le lot, de filtrer les anomalies et de reprendre un tri manuel. Le bouton « Le parcours » relie les étapes aux fichiers Python.

### Vérification de la séance

- 28 tests Python réussis avec le ZIP des huit PDF. Les appels réseau sont simulés dans les tests du modèle.
- Trois parcours dans Chromium avec Playwright. Import, contrôle des montants, offres, correction de type, navigation au clavier, glisser-déposer, gestion de la clé et retrait de pièces vérifiés. Affichage contrôlé de 320 à 1 440 pixels de large.
- Après relecture, contrôle de cohérence HT + TVA avec une tolérance d’arrondi de 0.02 CHF. La comparaison QR et TTC reste stricte.
- Les doublons ne bloquent plus le ZIP. Un lot masqué par le filtre ne peut pas être lancé. Une panne suspend les appels, tandis qu’un refus limité à une pièce laisse passer la suivante. Scénarios rejoués après correction.

### Essai du lot

Lors de l’essai en séance sur les huit PDF, six pièces ont obtenu le statut « OK ». Les deux autres appellent une vérification, le 04 pour son QR sans montant et le 05 pour l’écart de 21.70 CHF. Le statut mesure les contrôles prévus par le programme. La qualité de chaque champ reste à mesurer.

### Guide du parcours

Objectif pédagogique, suivre la même facture du point de vue de la réception, du traitement assisté et du code. Conserver la boîte de réception dans son onglet pendant la lecture du guide.

1. Tester l’ouverture, les ressources locales et l’absence d’appel aux API.
2. Proposer trois niveaux de lecture et une comparaison des montants sur une copie fictive du 05.
3. Décrire le travail manuel, le traitement assisté et les échanges techniques. Afficher chaque processus en schéma simplifié, en BPMN détaillé ou en texte.
4. Vérifier les parcours au clavier et sur écran étroit, le retour à la fiche initiale et les contrôles du lot.

### Résultat du guide

Le bouton « Le parcours » ouvre le guide dans la page et le lien `/#parcours` ouvre directement cet écran. Les trois niveaux s’appuient sur un exemple fixe de la facture de menuiserie. Changer le montant du QR dans l’exemple ne modifie aucune pièce. Le scénario sans IA représente le travail de la réception hors application. Le seuil de 80 % est un choix du programme.

- 29 tests Python réussis avec l’archive du cours. Les ressources du guide sont accessibles sans clé. Le tri et l’extraction ont été simulés pour ces vérifications.
- Dans Chrome, contrôle des trois niveaux, des six schémas et de leurs versions texte, des quatre montants ou situations du QR et du retour à la boîte. Les changements de vue conservent la séance et ne déclenchent aucun envoi.
- Après relecture, les deux montants sont alignés sur des lignes distinctes et les branches restent verticales sur mobile. Le diagramme distingue le texte absent, le type incertain et la confirmation manuelle. Vérifications de 320 à 1 440 pixels, puis nouvel essai du lot, des erreurs et de la reprise.

### Temps de travail de la réception

1. Comparer le tri manuel des huit PDF au lancement du lot et montrer les exceptions du 04 et du 05.
2. Distinguer dans les schémas les actions de la réception, les opérations automatiques et la reprise sur alerte.
3. Calculer le temps de travail économisé à partir de deux durées saisies, en séparant le temps actif de l’attente.
4. Rejouer la simulation du QR, les différentes vues, la navigation au clavier et le retour à la fiche initiale.

Le lien `/#bpmn` ouvre la comparaison. Une icône et un libellé identifient chaque action de la réception et chaque tâche automatique. Sur l’exemple des huit pièces, si le QR du 05 est corrigé, seule la fiche du 04 reste signalée. Le calcul de temps utilise les durées données par le lecteur. Aucune durée réelle du lot n’a été mesurée.

Les 30 tests Python passent. Une connexion locale a été interrompue au premier essai du test de limite de requêtes sous Windows. Le test isolé puis les suites complètes suivantes sont passés. Les contrôles dans Chrome couvrent les vues du guide sur sept largeurs de 320 à 1 440 pixels, le clavier, les simulations et la conservation de la fiche. Les parcours d’import, de traitement simulé et de reprise ont été rejoués sans appel externe.

### Comparer le travail manuel, le logiciel et le modèle

1. Reprendre dix-sept repères communs au traitement d’un PDF, de sa réception à sa fiche. Distinguer le travail de la réception, les automatismes du logiciel et les appels au modèle.
2. Permettre de suivre la facture 05 dans les trois scénarios et de comparer les temps actifs pour les mêmes huit pièces. Conserver une vue technique propre au fonctionnement réel.
3. Protéger les coordonnées de paiement pendant une présentation et demander confirmation avant le retrait d’une pièce.
4. Contrôler les rôles, les embranchements et les écarts de durée, puis rejouer les parcours du guide et du lot sur ordinateur et téléphone.

Le guide compare A (manuel), B (logiciel sans IA) et C (logiciel avec IA). A et B sont des illustrations. La vue technique décrit C. Le bouton « Suivre la facture 05 » montre les trois responsables possibles à cinq moments du parcours. Les durées saisies par le lecteur permettent de distinguer l’apport du logiciel, celui de l’IA et le gain total.

La boîte demande confirmation avant un retrait. Le texte extrait et les coordonnées du QR apparaissent à l’ouverture de leur section et sont retirés de la page quand elle se referme. L’original et les données envoyées lors du traitement restent inchangés. La relecture a aussi précisé que la fiche reste dans le tableau de la séance.

- Les 30 tests Python avec l’archive du cours et les trois tests JavaScript passent. Après une interruption locale sous Windows, la vérification a montré que le client de test envoyait un PDF même pour lire une page. Les requêtes GET du test partent désormais sans fichier. Trois exécutions consécutives de la suite Python ont réussi.
- Vérification dans Chrome sur six largeurs de 320 à 1 440 pixels. Les vues métier et technique, les cinq moments du 05, les durées, les alertes, la navigation au clavier et le retour à la fiche ont été contrôlés.
- Les huit pièces ont été rejouées avec les réponses des deux API simulées. Les contrôles couvrent aussi la fermeture des sections de la fiche, l’annulation et la confirmation du retrait, les erreurs, les doublons et la reprise du lot. Aucun crédit API utilisé pour ces essais.

### Suite

Faire relire le guide par l’équipe. La demande de fusion reste en brouillon.

Les deux issues ouvertes sont attribuées à `johxpp`. Les [tests de justesse et de stabilité (#3)](https://github.com/frederic-ulrich-dev/pipeline-documents-bfia/issues/3) fourniront la référence pour [comparer Infomaniak et OpenAI (#4)](https://github.com/frederic-ulrich-dev/pipeline-documents-bfia/issues/4).

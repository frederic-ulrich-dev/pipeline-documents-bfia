# Traitement des documents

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

Les bonus restent à l’équipe. Aucun déploiement prévu.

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

### Suite

Faire relire le guide par l’équipe. La demande de fusion reste en brouillon. Les deux bonus restent séparés.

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

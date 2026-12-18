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

### Suite

Essayer d’abord le 01 dans le navigateur avec une clé personnelle saisie dans l’application. Le fonctionnement réel des deux API, les champs extraits et le seuil de tri restent à confirmer sur le lot. La demande de fusion reste en brouillon. Aucun des deux bonus n’est inclus.

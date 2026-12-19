# Vers une version commercialisable

## 19 décembre 2026

> **Mise à jour du 19.12** : la cible est tranchée, ce sera un **outil d’entreprise** (hôtels, PME) accessible sur invitation, et non le grand public. La suite est dans `PRD.md`.

Le professeur a validé l’exercice. Nous voulons maintenant en faire un produit vendable au grand public. Ce document liste ce qui manque, dans l’ordre où il faut s’en occuper. Chaque point est marqué **FAIT** (constaté dans le code ou en essai) ou **HYPOTHÈSE** (à vérifier avant d’y mettre du temps).

### Point de départ

- **FAIT** : l’application tourne en local (`app.py`, serveur HTTP de la bibliothèque standard Python). Elle n’a ni compte utilisateur ni base de données. Les fiches restent dans l’onglet et disparaissent quand on recharge la page.
- **FAIT** : chaque utilisateur colle sa propre clé OpenAI. Elle est gardée en mémoire dans l’onglet et perdue au rechargement.
- **FAIT** : la version Docker + Nginx tourne sur le Mac mini de Jonnhy. On n’y accède que par un tunnel SSH via Tailscale.
- **FAIT** : 53 tests Python et 3 tests JS passent. Le test de justesse donne 36 valeurs justes sur 36, et 10 lectures identiques sur 10, sur trois PDF du cours.

### Ce qui bloque la vente

1. **La clé OpenAI.** Un client grand public n’a pas de clé OpenAI. La clé doit rester sur le serveur, et c’est nous qui payons les appels. → Étape 1, sur cette branche.
2. **Les comptes.** **FAIT** : sans comptes, toute personne qui atteint le serveur peut dépenser notre clé. C’est pour ça que le serveur doit rester fermé au public tant qu’il n’y a ni comptes ni quotas.
3. **Le serveur.** **FAIT** : la documentation Python déconseille `http.server` en production. Il faudra passer à un vrai framework web (choix à faire en équipe).
4. **La conservation des documents.** Deux options : un historique des fiches (base de données chiffrée, sauvegardes), ou « rien n’est conservé », présenté comme un argument de confidentialité.
5. **Les données personnelles.** **FAIT** : les PDF des factures et des offres sont envoyés à OpenAI. Pour vendre en Suisse et dans l’UE, il faut une politique de confidentialité (nLPD et RGPD), informer l’utilisateur et déclarer OpenAI comme sous-traitant. **HYPOTHÈSE** : un modèle hébergé en Suisse (Infomaniak, l’ancien bonus 2) serait un vrai argument de vente.
6. **L’hébergement.** Le Mac mini convient pour nos essais, pas pour des clients. Il faudra un nom de domaine en HTTPS, un hébergeur fiable, des sauvegardes et une surveillance.
7. **Le paiement.** Abonnement ou paiement au document, par exemple avec Stripe. Avant de fixer un prix, il faut connaître le **coût réel d’un document**, qui n’est pas encore mesuré.
8. **La qualité.** Le test de justesse ne couvre que trois PDF. Jonnhy prépare un lot de documents fictifs. On l’ajoutera aux références pour mesurer la justesse avant chaque mise à jour.
9. **La cible.** **HYPOTHÈSES** à trancher : (a) les particuliers en Suisse, avec les factures QR du ménage ; (b) les indépendants et les PME, avec les factures fournisseurs et un export comptable. La cible détermine les écrans, le prix et les exports.

### Étapes

1. **Clé OpenAI chiffrée côté serveur** : on n’a plus à la recoller après chaque rechargement. *(fait sur cette branche, #7)*
2. **Mesures** : coût par document et justesse sur le lot de documents fictifs.
3. **Décisions d’équipe** : cible, framework, conservation des documents, hébergeur et modèle (OpenAI ou suisse).
4. **Comptes et quotas**, puis **paiement**, puis **mise en ligne publique** avec les pages légales.

Aucune ouverture publique avant l’étape 4.

# PRD · Boîte de réception en ligne

**Version 1 · 19 décembre 2026** · rédigé à partir des décisions de Jonnhy (issue #8). À relire par l’équipe avant tout code.

Les points marqués **FAIT** sont constatés dans le code ou en essai. Ceux marqués **HYPOTHÈSE** sont à vérifier. Ceux marqués **À DÉCIDER** attendent une réponse.

## 1. En une phrase

Un outil en ligne pour **entreprises** (hôtels, PME). Les personnes invitées se connectent par **lien magique**, déposent leurs factures et offres, et obtiennent des fiches contrôlées. L’équipe connaît à chaque instant **ce que chaque document coûte**, par modèle, pour optimiser le rapport qualité/coût et fixer le prix facturé aux clients.

## 2. Décisions prises

| # | Sujet | Décision |
|---|---|---|
| 1 | Accès | **Sur invitation.** Seuls les e-mails ajoutés par un administrateur reçoivent un lien. Pas d’inscription libre. |
| 2 | Conservation | **Fiches et PDF conservés 5 jours**, puis effacés automatiquement. |
| 3 | Hébergement | **Mac mini de Jonnhy** (Docker), publié sur un sous-domaine que Jonnhy fournira. |
| 4 | E-mails | **Postmark**, pour l’envoi des liens magiques. |
| 5 | Cible | **Outil d’entreprise** : on garde le métier et le ton actuels (hôtel, PME). L’interface de Fred reste la référence. |
| 6 | Priorité produit | **Consommation visible** : jetons, quotas et coût par modèle, par opération, par document, par utilisateur et par entreprise. |

## 3. Ce qui existe déjà (FAIT)

- Le pipeline (`lecture.py`, `pipeline.py`, `modele.py`, `controle.py`) trie, lit le QR, extrait et contrôle. Il est couvert par 62 tests.
- L’interface vanilla JS de Fred : liste, fiche, guide, test de justesse.
- La clé OpenAI est chiffrée côté serveur (`coffre.py`, PR #9).
- Docker et Nginx tournent sur le Mac mini, accessibles uniquement par Tailscale.
- **PR #10 (brouillon, Jonnhy)** : un banc d’essai de 200 documents fictifs avec corrigé. Il enregistre déjà l’objet `usage` (jetons) de chaque appel et sort un rapport de justesse et de coût. C’est la base de l’optimisation qualité/coût (§7).
- **Issue #11 (Fred)** : un lecteur avec le PDF original à gauche et les explications au survol à droite. Fred travaille sur l’interface.
- Le serveur actuel (`http.server` de la bibliothèque standard) n’a ni comptes, ni cookies, ni base de données.

## 4. Utilisateurs et rôles

- **Administrateur** (Jonnhy, au départ) : invite des entreprises et des utilisateurs, fixe les quotas, saisit les tarifs des modèles, consulte toute la consommation, exporte les relevés.
- **Utilisateur d’une entreprise** (par exemple la réception de l’hôtel) : se connecte, traite ses documents, voit **son quota restant**, retrouve les fiches des 5 derniers jours de **son entreprise uniquement**.

Chaque utilisateur appartient à **une entreprise**. C’est l’unité de quota et de facturation.

## 5. Parcours principaux

1. **Invitation** : l’administrateur saisit un e-mail et une entreprise. La personne reçoit un e-mail d’invitation.
2. **Connexion** : la personne entre son e-mail sur la page de connexion et reçoit un lien. Le lien ouvre une page avec un bouton « Me connecter ». La session commence au clic.
3. **Traitement** : on retrouve le parcours actuel (déposer, traiter, consulter, trier à la main). Avant un lot, on affiche le nombre d’appels prévus et le **quota restant**.
4. **Historique** : la liste montre les documents de l’entreprise encore conservés, avec leur date d’effacement.
5. **Consommation** (administrateur) : un tableau de bord et un export mensuel par entreprise.
6. **Déconnexion** et **suppression** : un utilisateur peut effacer ses documents à tout moment.

## 6. Connexion par lien magique

- Le lien contient un jeton aléatoire de 32 octets. La base n’en garde que **l’empreinte SHA-256**. Le jeton est **à usage unique** et **expire après 15 minutes**.
- **Le lien n’ouvre pas la session tout seul.** Il affiche une page avec un bouton, et la session s’ouvre au clic (POST). Sans ça, les antivirus de messagerie qui visitent les liens « consommeraient » le jeton.
- Les e-mails qui ne sont pas sur la liste d’invitation reçoivent **la même réponse à l’écran**, sans envoi. On ne peut pas deviner qui a un compte.
- **Limites** : 3 liens par e-mail toutes les 15 minutes, et une limite par adresse IP.
- **Session** : cookie `HttpOnly`, `Secure`, `SameSite=Lax`. La base n’en garde que l’empreinte. Durée de 7 jours, prolongée à l’usage (**À DÉCIDER** : la durée). Déconnexion possible sur tous les appareils.
- La vérification d’origine des POST, déjà présente dans `app.py`, est conservée.
- **Postmark** : les envois partent d’une adresse du domaine du sous-domaine. Il faut ajouter les enregistrements DKIM et Return-Path chez le gestionnaire DNS.

## 7. Consommation, quotas et rapport qualité/coût (priorité)

### 7.1 Ce qu’on mesure, à chaque appel au modèle

| Donnée | Exemple |
|---|---|
| Entreprise, utilisateur, document | Hôtel Les Mélèzes · reception@… · doc #412 |
| Opération | `tri` ou `extraction` |
| Fournisseur et modèle exact | `openai` · `gpt-6-luna` |
| Jetons d’entrée, dont jetons en cache, jetons de sortie, jetons de raisonnement (si fournis) | 1 840 · 0 · 212 · 96 |
| Durée, résultat | 2,4 s · 200 |
| Coût calculé | 0,0031 USD |

On reprend la technique du banc d’essai de la PR #10 : une enveloppe autour de l’appel au modèle lit l’objet `usage` de la réponse. `modele.py` n’a pas à changer de comportement. **Aucun contenu de document** n’est enregistré dans ces mesures. Elles survivent donc à l’effacement des 5 jours et servent de base à la facturation.

### 7.2 Tarifs des modèles

- Une table de tarifs **saisie par l’administrateur** : prix par million de jetons d’entrée, d’entrée en cache et de sortie, devise, et date d’effet.
- Les tarifs sont **versionnés** : le coût d’un appel passé reste calculé au tarif de son jour.
- Les prix viennent de la page tarifaire du fournisseur, recopiés à la main. Ils ne sont jamais devinés ni codés en dur.
- **HYPOTHÈSE** : OpenAI facture en USD. On affiche aussi un montant en CHF, à un taux saisi par l’administrateur.

### 7.3 Quotas et garde-fous

- **Par entreprise** : un nombre de documents par mois, fixé par l’administrateur. Quand il est atteint, un message clair s’affiche et rien n’est envoyé au modèle.
- **Plafond global** : un budget maximum par jour, en devise. Une fois atteint, plus aucun appel n’est fait. Ça protège la clé, même en cas d’abus.
- **Par utilisateur** : les limites de fréquence actuelles (30 traitements par minute) sont conservées.

### 7.4 Ce qu’on affiche

- **Utilisateur** : « 37 documents sur 200 ce mois-ci », et ce qu’un lot va consommer avant de le lancer.
- **Administrateur** :
  - un tableau par période, entreprise, utilisateur, modèle et opération : documents, appels, jetons, coût total, **coût moyen par document**, coût du document le plus cher, part du tri et de l’extraction ;
  - le **prix suggéré** par entreprise : coût multiplié par une marge fixée par l’administrateur ;
  - un **export CSV mensuel** par entreprise, comme base de facture. Pas de paiement en ligne.

### 7.5 Optimiser le rapport qualité/coût

- Un **profil de pipeline** fixe le modèle utilisé pour le tri et celui pour l’extraction. L’administrateur choisit le profil actif. Chaque mesure garde le profil qui l’a produite.
- Le **banc d’essai (PR #10)** passe chaque profil candidat sur les 200 documents. On obtient pour chacun la justesse (par champ, par type, par langue) et le coût par document.
- Une page **« Comparer les profils »** montre la justesse en fonction du coût, et met en évidence le profil le moins cher qui atteint le seuil de justesse fixé (**À DÉCIDER** : le seuil).
- Infomaniak (issue #4) devient un candidat comme un autre, et un argument « hébergé en Suisse ».

## 8. Conservation des documents (5 jours)

- Les PDF sont stockés **chiffrés** sur le disque du Mac mini, avec une clé de données distincte de la clé OpenAI. Les fiches sont dans la base.
- Une **purge automatique** toutes les heures efface les PDF et les fiches de plus de 5 jours. Chaque fiche affiche sa date d’effacement.
- Les mesures de consommation (§7.1) restent : elles ne contiennent aucun contenu de document.
- Un utilisateur peut effacer un document ou tous les documents de son entreprise immédiatement.

## 9. Architecture

- **Serveur** : passage de `http.server` à **FastAPI + Uvicorn** (**À DÉCIDER avec Fred**). Les modules du pipeline restent inchangés. **Les routes `/api/…` actuelles gardent le même contrat**, pour que l’interface de Fred continue de fonctionner sans modification.
- **Base** : **SQLite** en mode WAL, un seul fichier dans un volume Docker. Tables : `entreprises`, `utilisateurs`, `invitations`, `liens_magiques`, `sessions`, `documents`, `appels_modele`, `tarifs`, `profils`, `quotas`. Migrations versionnées.
- **Clés** : la clé OpenAI reste dans le coffre (PR #9). La clé de chiffrement des PDF et le jeton Postmark passent par le même mécanisme.
- **Publication** : Nginx reste devant. Le sous-domaine en HTTPS passe par un **tunnel sortant** depuis le Mac mini, sans ouvrir de port sur la box. **HYPOTHÈSE à vérifier** : Cloudflare Tunnel demande que le DNS du domaine soit géré chez Cloudflare. Tailscale Funnel, déjà actif sur le Mac mini, ne donne que des adresses `*.ts.net`.
- **Sauvegarde** : une copie quotidienne de la base (comptes, tarifs, consommation). Les PDF n’ont pas besoin de sauvegarde, puisqu’ils durent 5 jours.
- **Journaux** : sans contenu de document, sans IBAN, sans jeton.

## 10. Confidentialité et pages légales

- Une page **Confidentialité** (nLPD/RGPD) : quelles données, pourquoi, 5 jours de conservation, OpenAI comme sous-traitant (le PDF lui est envoyé), droit d’effacement.
- Des mentions sur la page de connexion. Une adresse de contact.
- **HYPOTHÈSE** : les conditions d’utilisation des données par l’API OpenAI (durée de rétention, entraînement) doivent être relues sur leur page officielle avant la mise en ligne.

## 11. Collaboration : qui touche quoi

- **Fred, interface (#11)** : le lecteur PDF et les explications au survol, dans `interface/`. On n’y touche pas pendant son chantier.
- **Côté serveur** (Jonnhy et Claude) : FastAPI, base, connexion, consommation, purge, déploiement. On garde le contrat des routes existantes.
- **Nouveaux écrans** dans des fichiers à part, pour éviter les conflits : `interface/connexion.html`, `interface/consommation.js`, etc. L’historique et le quota doivent s’afficher dans la liste existante (`session.js`). On les intègre **avec Fred**, après la fusion de #11.
- **Banc d’essai (PR #10)** : à fusionner avant le §7.5.
- **David (parcours d’apprentissage, `ACCOMPAGNEMENT.md`)** : 9 tâches `parcours-david` (#13 à #21). Ce sont des textes, des relevés, une recette, et trois petits modules Python à contrat fixe (`retention.py`, `invitations.py`, `export_conso.py`), repris tels quels par E3, E5 et E6. **Jonnhy et Claude n’y travaillent pas.** Ces étapes avancent sans les attendre : en attendant, elles utilisent une version provisoire, remplacée par le module de David une fois sa PR fusionnée.
- **À clarifier** : la branche `claude/affectionate-lovelace-1w82t7` contient un autre générateur et des **PDF commités**, contrairement à la règle du dépôt. Elle fait doublon avec la PR #10.

## 12. Étapes (une issue par étape)

| Étape | Contenu | Terminée quand |
|---|---|---|
| E1 | Mesure de la consommation sur l’app actuelle : enveloppe `usage`, journal des appels, tarifs | Chaque traitement enregistre ses jetons et son coût. Tests verts. |
| E2 | Socle FastAPI, à fonctionnalités identiques | Les 62 tests et l’interface de Fred fonctionnent sans changement. |
| E3 | Base SQLite, entreprises, invitations, lien magique (Postmark) | Connexion de bout en bout avec une adresse de test. Liens expirés ou réutilisés refusés. |
| E4 | Quotas, plafond journalier, affichage du quota | Un quota atteint bloque l’appel avant OpenAI. |
| E5 | Conservation chiffrée 5 jours, purge, historique | Un document de plus de 5 jours disparaît, PDF et fiche compris. |
| E6 | Tableau de bord de consommation et export CSV | Coût par document, modèle et entreprise visible. L’export s’ouvre dans Excel. |
| E7 | Mise en ligne : sous-domaine, HTTPS, Postmark DKIM, page Confidentialité | L’adresse publique fonctionne. Sans invitation, aucun accès. |
| E8 | Profils de pipeline et comparaison qualité/coût avec le banc | Le graphique justesse/coût est disponible pour au moins 2 profils. |

E1 vient en premier : il sert tout de suite à mesurer les essais en cours, et ne dépend ni des comptes ni du nouveau serveur.

## 13. Hors périmètre (version 1)

Le paiement en ligne, l’inscription libre, l’application mobile native, l’intégration directe à un logiciel comptable, et le multilingue de l’interface.

## 14. À décider

1. Le **sous-domaine** et le **gestionnaire DNS** du domaine (cela détermine le tunnel).
2. **Fred est-il d’accord pour passer à FastAPI** ? Il touche `app.py`, mais garde le contrat des routes.
3. Les **quotas** de départ : documents par mois par entreprise, et plafond journalier global.
4. La **durée de session**, proposée à 7 jours.
5. Le **seuil de justesse** visé pour choisir le profil le moins cher.
6. La **marge** à appliquer pour le prix suggéré.

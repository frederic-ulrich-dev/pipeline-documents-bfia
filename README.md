# Le pipeline de documents

Exercice BFIA, module 2. L’hôtel fictif Les Mélèzes SA reçoit des factures, des offres et du courrier dans la même boîte. Notre application traite chaque PDF et ajoute une fiche au tableau avec un statut calculé par le programme. L’autre objectif de l’exercice est de savoir partir de la même version, travailler en parallèle, relire et réunir nos changements sur GitHub.

[Énoncé et PDF dans l’espace de cours](https://bfia-26.polpi-consulting.ch/m2/s10/pipeline)

## Organisation à trois

Prenons dix minutes au lancement pour confirmer la répartition, le langage et le format des données. La proposition ci-dessous donne à chacun un résultat à livrer, des fichiers et un relecteur.

| Compte GitHub | Partie et premier résultat | Fichiers proposés si nous choisissons Python | Relecteur |
| --- | --- | --- | --- |
| `johxpp` | Tri. Extraire le texte d’un PDF et obtenir un type exploitable ou un tri manuel. | `tri.py`, `tests/test_tri.py` | `nannospeed` |
| `nannospeed` | Lecture. Décoder le QR d’une facture et produire les champs structurés d’une facture ou d’une offre. | `lecture.py`, `tests/test_lecture.py` | `frederic-ulrich-dev` |
| `frederic-ulrich-dev` | Intégration. Relier le tri et la lecture au tableau, calculer les statuts et vérifier le parcours complet. | `app.py`, `controle.py`, `tests/test_parcours.py` | `johxpp` |

Frédéric coordonne les changements communs et fusionne les demandes après relecture. Une personne qui a besoin d’un champ supplémentaire ou d’une modification dans le fichier d’un collègue en parle avant de l’éditer. Quand nous modifions le format partagé, la décision et l’exemple correspondant sont mis à jour dans le README avec la demande de fusion.

**Proposition technique.** Python permet de tester séparément le tri, la lecture du QR et les contrôles. Une page HTML avec des scripts est aussi une option prévue par l’exercice. Choisissons ensemble avant de créer les fichiers.

## Ouvrir le même dépôt dans Claude Code

1. Chaque personne ouvre Claude Code dans le navigateur, avec un compte qui donne accès aux sessions cloud. Connectez votre propre compte GitHub, celui de la ligne qui porte votre tâche. Si la liste est vide, vérifiez le compte connecté et les autorisations de votre organisation Claude, le cas échéant (Anthropic, s. d.). [Ouvrir Claude Code](https://claude.ai/code)
2. Sélectionnez le dépôt `frederic-ulrich-dev/pipeline-documents-bfia`. Pour une nouvelle tâche, partez de `main`, la branche de référence. Pour continuer une tâche, reprenez la même session ou la branche déjà poussée sur GitHub.
3. Demandez à la session de lire ce README et de vérifier le dépôt, sa branche et les fichiers déjà modifiés. Utilisez une branche par tâche et une seule session qui écrit dessus. Gardez la branche proposée par Claude Code si la session en crée une.
4. Dans votre canal d’équipe, annoncez votre tâche, le nom de la branche et les fichiers que vous prenez. Partagez le lien de la demande de fusion dès son ouverture. Après chaque fusion, indiquez ce qui est disponible dans `main` et si un collègue doit synchroniser sa branche.

Message de départ à adapter dans chaque session.

```text
Je travaille avec le compte [mon pseudo GitHub] dans frederic-ulrich-dev/pipeline-documents-bfia.
Lis README.md et vérifie ma branche avant de modifier quoi que ce soit.
Ma tâche est [ma tâche] et mes fichiers sont [mes fichiers].
Vérifie le format convenu et l’état des branches. Donne-moi le premier test de ma partie.
Si ma tâche a besoin d’un changement commun, propose-le à l’équipe avant de toucher aux autres fichiers.
À la fin, montre le test effectué et le diff à relire.
```

## Se synchroniser et relire

Un **commit** enregistre une étape sur votre branche. `push` l’envoie sur GitHub. Une **pull request** (PR) permet aux autres de relire les changements et de les fusionner dans `main` (GitHub, s. d.).

- **Au début d’une tâche.** Vérifiez que le dossier de travail est propre et récupérez `main`. Dans Claude Code, utilisez la branche assignée à la session. Dans un terminal local, les commandes ci-dessous illustrent la création d’une branche pour le tri.
- **Pendant la tâche.** Commencez par un exemple qui vérifie le résultat attendu. Faites des commits courts. Poussez votre branche sur GitHub et ouvrez une PR vers `main`, en brouillon si le travail continue. Dans Claude Code, la carte **Changes** permet de relire les changements et de créer la PR une fois les commits poussés (Anthropic, s. d.).
- **Après une fusion dans `main`.** Si vous avez encore une branche en cours, récupérez puis intégrez la nouvelle version sur cette branche quand votre dossier de travail est propre. En cas de conflit, `git status` indique les fichiers à traiter avec le collègue qui les connaît. Rejouez les tests après avoir résolu le conflit.
- **Avant la fusion.** L’auteur donne le lien de la PR, les changements effectués, le test rejoué et ce qui reste à vérifier. Le relecteur regarde les fichiers modifiés et le résultat. Frédéric fusionne après validation et prévient le groupe.

Dans un terminal local, pour commencer la tâche de tri sur une branche neuve.

```bash
git status --short --branch
git fetch origin
git switch -c tri-pdf origin/main
```

Sur la branche de votre tâche, pour récupérer les changements déjà fusionnés.

```bash
git status --short --branch
git fetch origin
git merge origin/main
```

Après avoir relu et enregistré vos changements dans un commit, `git push -u origin HEAD` envoie la branche de travail sur GitHub. Vérifiez d’abord son nom avec `git status --short --branch`.

## Ce que l’application doit faire

| Étape | Entrée et résultat attendu |
| --- | --- |
| Trier | Extraire le texte du PDF, puis poser une question `choice` à `gpt-6-luna` avec `POST /v1/decisions`. Le type retenu est `facture`, `offre`, `autre` ou `incertain`. Si le type reste incertain, le document va au tri manuel. Le tri transmet le texte à l’API (OpenAI, s. d.-a). |
| Lire le QR d’une facture | Décoder l’IBAN, le montant et la référence avec une bibliothèque. En Python, le cours propose `pypdfium2` et `zxing-cpp`. En HTML, il propose `pdf.js` et `jsQR`. |
| Extraire les champs | Après la lecture du QR pour une facture, envoyer le PDF original à `POST /v1/responses` comme `input_file` avec `gpt-6-luna`. Un schéma JSON fixe les champs en sortie. Pour une facture, extraire le fournisseur, la date, le numéro, le HT, la TVA et le TTC. Pour une offre, extraire le fournisseur, la date, la validité et les lignes avec désignation, quantité et prix (OpenAI, s. d.-b, s. d.-c, s. d.-d). |
| Contrôler et afficher | Créer une fiche par PDF. Le programme vérifie les champs attendus et compare le montant du QR au total TTC quand les deux sont présents. Il affiche `ok` ou `à vérifier` et le motif du contrôle à faire. |

## Format partagé proposé

| Échange | Données |
| --- | --- |
| Du tri vers la lecture | Le nom du fichier, le PDF d’origine et le `type` issu du tri. Le cas `incertain` est mis dans la file manuelle. Le type confirmé permet de reprendre la lecture correspondante. |
| De la lecture vers les contrôles | `qr` avec l’IBAN, la référence et le montant disponible. `facture` ou `offre` avec les champs prévus par le schéma JSON. |
| Du contrôle vers le tableau | Une fiche avec `fichier`, `type`, `donnees`, `statut` et `motif`. Un document `autre` conserve une fiche minimale. Un document `incertain` reçoit `à vérifier` avec le motif `à trier à la main`. |

Les valeurs manquantes restent `null`. Représentez un montant par une chaîne décimale uniforme, par exemple `"1250.00"`, puis comparez les montants dans le programme avec un type décimal. Un montant QR absent est distinct de zéro. Une information requise absente ou un montant qui diffère déclenche `à vérifier`. La date peut être transmise au format `AAAA-MM-JJ` quand elle est connue.

Pour débloquer le travail en parallèle, convenons d’abord d’un exemple de fiche et d’une réponse simulée par type. Chacun peut vérifier sa partie avec ces exemples dans sa session, puis nous remplaçons les réponses simulées par les appels réels lors de l’intégration. Pour les essais réels, chacun utilise sa propre clé dans son environnement local. Gardez cette clé hors du code, de Git et des conversations. Le lot du cours se télécharge dans un dossier local d’essai.

## Vérifier le résultat

Le lot de cours contient huit PDF d’une page avec du texte lisible. Chaque fiche du tableau doit rester liée à son fichier d’origine.

| Documents | Contrôle à rejouer |
| --- | --- |
| `01-facture-laiterie.pdf` et `02-facture-blanchisserie.pdf` | Les QR se lisent et leurs montants concordent avec le total des factures. Commencer par le 01 pour vérifier le trajet du PDF au tableau. |
| `03-rechnung-kaffee.pdf` | Le document en allemand doit être classé comme facture. |
| `04-facture-electricien.pdf` | Le QR se lit et son montant est vide. La fiche demande une vérification avec un motif clair. |
| `05-facture-menuiserie.pdf` | Le montant du QR diffère du total de la facture. La fiche doit afficher `à vérifier`. |
| `06-offre-cuisine.pdf` et `07-offre-informatique.pdf` | Type `offre`. Vérifier l’en-tête et la présence de toutes les lignes. |
| `08-invitation-association.pdf` | Type `autre`. Le tableau contient une fiche minimale. |

La première démonstration traite le 01 de bout en bout. Puis vérifions les huit fiches, le passage au tri manuel avec un résultat simulé incertain et les motifs du 04 et du 05. Côté GitHub, la pratique est acquise quand chacun a poussé une branche, fait relire une PR et récupéré une modification fusionnée par l’équipe.

### Bonus après le parcours principal

1. Relever à la main les réponses de trois documents, dont le 05. Le programme compare les résultats champ par champ et mesure aussi la stabilité sur dix lectures d’un même document. Un bouton lance les deux tests. Rejouer les deux après chaque changement de modèle.
2. Essayer un modèle Infomaniak sur les mêmes documents et comparer les résultats. Pour cette variante, envoyer le texte extrait à l’interface compatible Chat Completions d’Infomaniak (Infomaniak, s. d.).

## Références

Anthropic. (s. d.). *Get started with Claude Code in the cloud*. Claude Code Docs. [Consulter la documentation](https://code.claude.com/docs/en/web-quickstart)

GitHub. (s. d.). *Requêtes de tirage*. Documentation GitHub. [Consulter la documentation](https://docs.github.com/fr/pull-requests/reference/pull-requests)

Infomaniak. (s. d.). *Create chat completion*. Infomaniak Developer Portal. [Consulter la référence de l’API](https://developer.infomaniak.com/docs/api/post/2/ai/%7Bproduct_id%7D/openai/v1/chat/completions)

OpenAI. (s. d.-a). *Decisions*. OpenAI API. [Consulter le guide](https://developers.openai.com/api/docs/guides/decisions)

OpenAI. (s. d.-b). *File inputs*. OpenAI API. [Consulter le guide](https://developers.openai.com/api/docs/guides/file-inputs)

OpenAI. (s. d.-c). *GPT-6 Luna*. OpenAI API. [Consulter les capacités du modèle](https://developers.openai.com/api/docs/models/gpt-6-luna)

OpenAI. (s. d.-d). *Structured model outputs*. OpenAI API. [Consulter le guide](https://developers.openai.com/api/docs/guides/structured-outputs)

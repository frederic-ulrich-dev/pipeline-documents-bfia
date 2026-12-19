# Le pipeline de documents

Exercice BFIA, module 2. L’hôtel fictif Les Mélèzes SA reçoit des factures, des offres et du courrier dans la même boîte. Notre application traite chaque PDF et ajoute une fiche au tableau avec un statut calculé par le programme. L’autre objectif de l’exercice est de savoir partir de la même version, travailler en parallèle, relire et réunir nos changements sur GitHub.

[Énoncé et PDF dans l’espace de cours](https://bfia-26.polpi-consulting.ch/m2/s10/pipeline)

## Lancer la boîte de réception

Depuis la racine du projet, dans le terminal PowerShell de VS Code avec Python 3.12, préparez une première fois l’environnement du projet.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

À chaque séance, démarrez le serveur local.

```powershell
.\.venv\Scripts\python.exe serveur.py
```

Ouvrez [la boîte de réception](http://localhost:8000). Si le port est déjà occupé, ajoutez `--port 8001` à la commande et ouvrez l’adresse indiquée. Pour arrêter le serveur, utilisez Ctrl+C dans le terminal. Sur macOS et Linux, utilisez `python3` pour créer l’environnement et `.venv/bin/python` pour les commandes suivantes.

1. Importez les PDF ou le ZIP du cours. Limites de la démo locale, 200 documents par lot, 10 pages par PDF, 8 Mo par fichier importé et 24 Mo de PDF par séance.
2. L’import lance la lecture locale, sans clé. Choisissez le 05, puis **Explorer le PDF**. Survolez le total, puis rejoignez le QR depuis le panneau. **Ouvrir le PDF** conserve l’accès au fichier d’origine dans un autre onglet.
3. Choisissez **Traiter ce PDF** pour enrichir une pièce avec le modèle. Vous pouvez saisir votre clé personnelle dans l’application. Le tri transmet le texte à OpenAI. L’extraction transmet le PDF complet des pièces classées, y compris les courriers. Ces appels peuvent être facturés.
4. Lancez les pièces restantes et sélectionnez **À vérifier**. Comparez le QR et le TTC du 05. Si le document est à trier à la main, choisissez son type et validez. La lecture reprend sans second appel de tri.

Le navigateur restaure les pièces et les fiches enregistrées après actualisation du même onglet. La clé collée est oubliée. **Retirer** demande confirmation et laisse le fichier d’origine sur le disque. Le traitement du lot envoie une requête par PDF, jusqu’à deux en parallèle. Le champ **Pièces à traiter** permet de limiter le nombre de documents envoyés.

### Présenter l’exercice

Dans **Le parcours**, choisissez **Présentation · 2 min** ou ouvrez [le diaporama](http://localhost:8000/#presentation). Les flèches changent de vue. **Notes** affiche le texte à dire sur l’écran partagé. La présentation utilise les chiffres de l’exercice, sans ouvrir vos PDF ni appeler le modèle. [Cinq pages à projeter hors connexion](docs/Les-Melezes-du-PDF-au-controle.pdf).

Pour montrer le survol, revenez à la boîte, choisissez la facture 05 et cliquez sur **Explorer le PDF**. Le bouton **Ouvrir le PDF** affiche l’original seul. Sur les anciennes fiches, le premier clic sur **Explorer le PDF** prépare les zones localement. Après une mise à jour du code, relancez le serveur et actualisez le même onglet.

Le montant du QR reste visible pour le contrôle. Dépliez **IBAN et référence du QR** ou **Texte du PDF** pour consulter le détail. Replier ces sections retire le contenu de la page affichée. Le PDF original contient toujours les informations de paiement, y compris quand le programme l’envoie à OpenAI.

### Explorer une pièce

Le sélecteur en haut du lecteur permet de changer de document. Les flèches changent de page. Le zoom agrandit la zone choisie. Un clic ou la touche Entrée épingle son explication. Échap la libère. Sur téléphone, **Choisir une zone** permet de sélectionner facilement les lignes serrées.

La couverture mesure la part des zones de texte et des QR repérés qui ont reçu une explication ou un contrôle concluant. Une ligne de tableau compte une seule fois, même si elle contient plusieurs montants. Sélectionnez l’un des cinq états pour retrouver ses passages sur le PDF.

| État | Signification | Compté dans les zones analysées |
| --- | --- | --- |
| Contrôlée | Le contrôle indiqué a réussi. | Oui |
| Descriptive | Le rôle du passage est identifié. | Oui |
| Anomalie | Le contrôle explique un écart. | Oui |
| À confirmer | Le résultat reste ambigu. | Non |
| Non analysée | Le passage a été repéré sans explication exploitable. | Non |

Le pourcentage est arrondi à l’entier inférieur. Une facture analysée à 100 % peut rester « À vérifier ». Un scan sans texte, une page vide ou un inventaire tronqué rendent le pourcentage indéterminé pour la pièce entière. Le lecteur affiche toujours la page. Il ne reconnaît pas les caractères dans une image.

Le programme utilise les coordonnées de `etablissement.py` pour vérifier le destinataire de facturation. La lecture locale reconnaît certains libellés français et allemands. Elle peut laisser des zones en attente, notamment sur des mises en page inhabituelles. Le traitement enrichi demande au modèle des explications reliées à des extraits du PDF. Le survol et les filtres n’appellent aucun modèle.

### Garder la clé OpenAI d’une séance à l’autre

Pour ne plus coller la clé à chaque actualisation, enregistrez-la une fois dans le coffre chiffré, depuis votre propre terminal :

```bash
.venv/bin/python coffre.py enregistrer   # saisie masquée : collez la clé puis Entrée
.venv/bin/python coffre.py etat          # vérifie, sans jamais afficher la clé
.venv/bin/python coffre.py supprimer     # efface le coffre
```

La clé est chiffrée dans `.env.chiffre`, ignoré par git. La clé qui la déchiffre est rangée hors du projet, dans `~/.config/boite-reception/cle-maitre` (lisible par vous seul). Le bouton affiche alors **Clé enregistrée**, et la page ne demande plus rien. Une clé collée dans la page reste prioritaire pour la séance. Chacun garde sa propre clé sur sa machine. Tant qu’il n’y a pas de comptes, toute personne qui atteint le serveur peut lancer des traitements payés avec cette clé : le serveur doit rester local ou derrière Tailscale.

### Suivre la consommation (jetons et coûts)

Chaque appel au modèle est noté dans `donnees/consommation.db` (ignoré par git) : opération (tri ou extraction), modèle, jetons d’entrée, en cache, de sortie et de raisonnement, durée, résultat. Aucun contenu de document n’y entre : le document n’est repéré que par l’empreinte de son PDF. Chaque fiche renvoyée par `/api/traiter` contient aussi un bloc `consommation` avec ce qu’elle a coûté.

Les prix ne sont jamais devinés. Recopiez-les depuis la page tarifaire officielle, en prix par million de jetons :

```bash
.venv/bin/python consommation.py tarif --modele gpt-6-luna --entree … --cache … --sortie … --ecriture-30m … --ecriture-12h … --devise USD --source https://…
.venv/bin/python consommation.py rapport                      # totaux par modèle et opération, coût moyen par document
.venv/bin/python consommation.py rapport --depuis 2026-12-01
```

Un tarif saisi plus tard s’applique aussi aux appels passés depuis sa date d’effet. Les jetons d’entrée écrits en cache ont leur propre prix : pour GPT-5.6 et les modèles suivants, 1,25 fois le prix d’entrée pour un cache de 30 minutes et 2,5 fois pour 12 heures. Sans prix d’écriture saisi, ils sont comptés au prix d’entrée. Le même rapport est disponible en JSON sur `/api/consommation`.

### Serveur FastAPI (étape E2)

`serveur.py` est la nouvelle version du serveur, construite avec FastAPI. Elle a exactement le même contrat que `app.py` : mêmes adresses, mêmes contrôles, mêmes messages. Les mêmes tests passent contre les deux serveurs (`tests/test_fastapi.py`). Docker utilise désormais `serveur.py`. En local, les deux se lancent de la même façon :

```bash
.venv/bin/python serveur.py      # FastAPI
.venv/bin/python app.py          # ancien serveur, gardé tant que l’équipe n’a pas décidé de le retirer
```

## Explorer le parcours sans clé

Dans la boîte de réception, ouvrez **Le parcours** ou accédez au [guide sur le serveur local](http://localhost:8000/#parcours). Le guide utilise un exemple fixe de la facture 05. Il ne lit pas les pièces de votre séance. Fermez-le avec **Retour à la boîte** ou la touche Échap pour retrouver la fiche sélectionnée.

1. En **Débutant**, faites coïncider le montant du QR et le total imprimé, puis introduisez un écart d’un centime. Observez le statut.
2. En **Moyen**, choisissez **Suivre la facture 05**. À chacun des cinq moments, comparez ce que font la réception, le logiciel et le modèle. Le dernier écran reprend le résultat de votre simulation du QR.
3. En **Expert**, suivez la branche **Facture** du schéma **Technique · C**. Ouvrez chaque activité pour retrouver les données reçues, le résultat et la fonction appelée.

Dans [la comparaison des processus](http://localhost:8000/#bpmn), choisissez un scénario puis **Simplifié**, **Détaillé** ou **Texte**. Les trois parcours métier partagent 17 repères, toutes branches comprises. Une facture et une offre empruntent des branches différentes.

| Scénario | Travail de la réception | Ce que fait le programme |
| --- | --- | --- |
| A · Manuel | Trier, saisir et vérifier les huit PDF avec un lecteur de QR indépendant. | La réception remplit elle-même le tableau. |
| B · Logiciel sans IA | Choisir le type et saisir les champs. | Lire le texte et le QR, contrôler la saisie et remplir le tableau. |
| C · Logiciel + IA | Lancer le lot, confirmer les types incertains et examiner les alertes. | Confier le tri et le relevé des champs au modèle. Python décode le QR et calcule le statut. |

A et B servent à la comparaison. C décrit le traitement de la boîte. Le bouton **Explorer le PDF** ouvre la lecture locale sans clé.

Dans **Estimer le temps gagné par la réception**, saisissez au moins deux durées en minutes pour les mêmes huit PDF. Incluez la vérification des alertes. Excluez l’attente pendant laquelle l’équipe est libre de faire autre chose. Les écarts A → B, B → C et A → C indiquent respectivement l’apport du logiciel, celui de l’IA et le gain total. Aucune durée n’est présumée.

Les leçons se trouvent dans `interface/index.html`, les étapes dans `interface/processus.js`, les schémas dans `interface/bpmn.js` et les simulations dans `interface/guide.js`.

## Suivre le traitement dans le code

| Étape | Fichier | Résultat |
| --- | --- | --- |
| Import et sélection | `interface/session.js` | Une liste de pièces dans l’onglet. |
| Réception locale | `app.py` et `lot.py` | Un PDF par requête de traitement. Le ZIP est ouvert en mémoire. |
| Lecture locale | `lecture.py` | Le PDF d’origine, son texte et, pour une facture, les champs décodés du QR. |
| Enchaînement | `pipeline.py` | Le tri, la lecture adaptée au type, puis le contrôle. |
| Repérage | `reperage.py` | Inventaire des zones par page et rendu couleur à la demande. |
| Appels distants | `modele.py` | Un choix et sa confiance, puis les champs et extraits adaptés au type de document. |
| Vérification | `controle.py` | Le statut et les motifs. Toute différence entre le QR et le TTC est signalée. Seule la comparaison de HT + TVA au TTC tolère un arrondi de deux centimes. |
| Affichage | `interface/fiche.js` | La ligne du tableau et sa fiche détaillée. |
| Explications | `analyse.py`, `lecture_lignes.py`, `bulletin.py`, `destinataire.py` | Rapprochement des extraits et des contrôles, avec leurs sources. |
| Lecteur | `couverture.py` et `interface/lecteur.js` | Décompte des états, filtres et navigation entre la page et ses explications. |

Le seuil initial de tri est fixé à 80 % dans `modele.py`. En dessous, en cas de choix incertain ou de texte absent, la pièce est à trier à la main.

Pour les bonus, utilisez `Document.ouvrir(nom, contenu_pdf)` puis `traiter(document, modele)` dans `pipeline.py`. Le modèle fournit `trier(texte)`, qui renvoie le type et le score, et `extraire(document, nature)`, qui renvoie les champs. Un second fournisseur peut utiliser `document.texte`. Les contrôles sont communs aux deux parcours.

Exemple de fiche de tri manuel.

```json
{
  "fichier": "courrier.pdf",
  "type": "incertain",
  "donnees": {},
  "statut": "à vérifier",
  "motif": "À trier à la main",
  "confiance": 0.55,
  "manuel": false
}
```

## Tests locaux

Ces tests n’envoient aucun document à un service distant. Pour inclure les huit PDF réels, indiquez le chemin du ZIP dans `LOT_PDF`. Sans cette variable, le test du lot est ignoré.

```powershell
$env:LOT_PDF = Join-Path $HOME "Downloads/pipeline-documents.zip"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Pour tester aussi les embranchements du guide, les rôles et le calcul des durées, lancez `node --test tests/guide.test.mjs` avec Node.js 24. Cette vérification est facultative. L’application fonctionne avec Python et les bibliothèques du projet.

## Organisation à trois

Frédéric prend le parcours principal en Python. Les deux bonus sont attribués à `johxpp` sur GitHub.

- [Bonus 1 · Tests de justesse et de stabilité (#3)](https://github.com/frederic-ulrich-dev/pipeline-documents-bfia/issues/3)
- [Bonus 2 · Intégration d’Infomaniak et comparaison avec OpenAI (#4)](https://github.com/frederic-ulrich-dev/pipeline-documents-bfia/issues/4)

<details>
<summary>Proposition de départ avant le choix de Python</summary>

| Compte GitHub | Partie et premier résultat | Fichiers proposés si nous choisissons Python | Relecteur |
| --- | --- | --- | --- |
| `johxpp` | Tri. Extraire le texte d’un PDF et obtenir un type exploitable ou un tri manuel. | `tri.py`, `tests/test_tri.py` | `nannospeed` |
| `nannospeed` | Lecture. Décoder le QR d’une facture et produire les champs structurés d’une facture ou d’une offre. | `lecture.py`, `tests/test_lecture.py` | `frederic-ulrich-dev` |
| `frederic-ulrich-dev` | Intégration. Relier le tri et la lecture au tableau, calculer les statuts et vérifier le parcours complet. | `app.py`, `controle.py`, `tests/test_parcours.py` | `johxpp` |

</details>

Frédéric coordonne les changements communs et fusionne les demandes après relecture. Une personne qui a besoin d’un champ supplémentaire ou d’une modification dans le fichier d’un collègue en parle avant de l’éditer. Quand nous modifions le format partagé, la décision et l’exemple correspondant sont mis à jour dans le README avec la demande de fusion.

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

## Format partagé

| Échange | Données |
| --- | --- |
| Du tri vers la lecture | Le nom du fichier, le PDF d’origine et le `type` issu du tri. Le cas `incertain` est mis dans la file manuelle. Le type confirmé permet de reprendre la lecture correspondante. |
| De la lecture vers les contrôles | `qr` avec l’IBAN, la référence et le montant disponible. `facture` ou `offre` avec les champs prévus par le schéma JSON. |
| Du contrôle vers le tableau | Avec `X-Lecteur: 1`, la fiche contient aussi `lecture` avec les pages et la couverture. Un document `autre` reçoit une extraction de courrier. Le parcours des bonus garde son format initial avec une fiche minimale pour le courrier. Un document `incertain` reste à trier à la main. |

Les valeurs manquantes restent `null`. Représentez un montant par une chaîne décimale uniforme, par exemple `"1250.00"`, puis comparez les montants dans le programme avec un type décimal. Un montant QR absent est distinct de zéro. Une information requise absente ou un montant qui diffère déclenche `à vérifier`. La date peut être transmise au format `AAAA-MM-JJ` quand elle est connue.

Les réponses simulées servent aux tests automatisés. Pour les essais réels, chacun utilise sa propre clé dans l’interface locale. Gardez cette clé hors du code, de Git et des conversations. Le lot du cours se télécharge dans un dossier local d’essai.

## Vérifier le résultat

Le lot de cours contient huit PDF d’une page avec du texte lisible. Chaque fiche du tableau doit rester liée à son fichier d’origine.

| Documents | Contrôle à rejouer |
| --- | --- |
| `01-facture-laiterie.pdf` et `02-facture-blanchisserie.pdf` | Les QR se lisent et leurs montants concordent avec le total des factures. Commencer par le 01 pour vérifier le trajet du PDF au tableau. |
| `03-rechnung-kaffee.pdf` | Le document en allemand doit être classé comme facture. |
| `04-facture-electricien.pdf` | Le QR se lit et son montant est vide. La fiche demande une vérification avec un motif clair. |
| `05-facture-menuiserie.pdf` | Le montant du QR diffère du total de la facture. La fiche doit afficher `à vérifier`. |
| `06-offre-cuisine.pdf` et `07-offre-informatique.pdf` | Type `offre`. Vérifier l’en-tête et la présence de toutes les lignes. |
| `08-invitation-association.pdf` | Type `autre`. Le lecteur distingue l’inscription avant le 10 décembre, la participation offerte et la cotisation de 350 CHF facturée ultérieurement. |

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

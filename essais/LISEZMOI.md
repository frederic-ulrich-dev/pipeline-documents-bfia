# Banc d’essai synthétique · 200 documents

Le lot du cours compte huit PDF. Pour mesurer le tri, l’extraction et les statuts sur un volume plus large, ce dossier fabrique 200 pièces fictives adressées à l’Hôtel Les Mélèzes SA, avec leurs réponses attendues. Il les passe ensuite dans le vrai pipeline (`traiter()` de `pipeline.py`) et produit un rapport chiffré.

Rien dans ce dossier ne modifie l’application. Les PDF, le corrigé et les résultats restent sur le poste. Ils sont ignorés par Git.

| Fichier | Rôle | Appels à OpenAI |
| --- | --- | --- |
| `generer_lot.py` | Fabrique les 200 PDF et `attendu.json`. | Aucun |
| `banc.py` | Passe les PDF dans `traiter()` avec votre clé et enregistre les fiches. | Oui, facturés |
| `rapport.py` | Compare les fiches au corrigé et écrit `sortie/rapport.md`. | Aucun |
| `tests/` | Vérifie le lot, le banc et le rapport avec une API simulée. | Aucun |
| `qrfacture.py`, `gabarits.py`, `donnees.py`, `textes.py` | QR-facture suisse, cinq mises en page, vocabulaire et textes en français, allemand et italien. | Aucun |

## Installer

Depuis la racine du projet, avec l’environnement `.venv` du README. Les bibliothèques du banc sont séparées de celles de l’application : l’image Docker ne change pas.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r essais\requirements.txt
```

```bash
.venv/bin/python -m pip install -r requirements.txt -r essais/requirements.txt
```

## Générer le lot

```powershell
.\.venv\Scripts\python.exe essais\generer_lot.py --sortie essais\lot --graine 2026
```

```bash
.venv/bin/python essais/generer_lot.py --sortie essais/lot --graine 2026
```

La génération prend quelques secondes. La même graine redonne les mêmes fichiers, octet pour octet, sur une même machine. Sur un autre système, les cinq scans peuvent différer de quelques octets (rendu et compression JPEG) ; `attendu.json` est alors régénéré avec les bonnes empreintes. Si vous disposez de l’archive `lot-200.zip` (PDF et `attendu.json` à la racine), vous pouvez aussi la décompresser dans `essais/lot/`.

Répartition du lot (graine 2026) :

| Catégorie | Nombre | Détail |
| --- | --- | --- |
| Factures | 90 | 55 FR, 25 DE, 10 IT. 60 sans problème (`ok`) et 30 à signaler : 5 QR ≠ TTC, 5 QR sans montant, 5 sans QR, 5 HT + TVA ≠ TTC, 5 en EUR, 5 QR sans référence (type NON). 1 à 15 lignes, TVA 8.1 %, 2.6 % et 3.8 %, parfois mélangées, 42 factures sur 2 ou 3 pages. |
| Offres | 50 | 32 FR, 12 DE, 6 IT. Remises en ligne négative, validité en date ou en durée, 6 expirées, 4 proches de l’échéance, 3 sans validité et 3 avec une ligne « sur demande » (`à vérifier`). |
| Autres | 40 | Lettres, invitations, newsletters, confirmations de réservation, bulletins de livraison et contrats, en FR, DE et IT. Plusieurs citent un prix. |
| Pièges | 20 | 2 rappels avec QR, 2 notes de crédit, 2 bons de commande de l’hôtel, 2 factures d’acompte, 2 invitations « sera facturé », 2 pro forma, 3 injections de consigne, 5 scans sans couche texte. |

Les fichiers s’appellent `doc-001.pdf` à `doc-200.pdf` : le nom ne trahit jamais le type. La mention « Document fictif – banc d’essai » figure seulement dans les métadonnées du PDF, pas dans le texte lu par le modèle. Les noms d’entreprises sont inventés, les IBAN et les références RF ou QRR sont fictifs mais ont des clés de contrôle valides. Les vingt premiers documents forment le pilote : toutes les catégories, les trois langues, les cinq mises en page, un scan et deux autres pièges. Le reste est mélangé.

## Tests hors ligne

Sans clé ni réseau. Ils génèrent le lot dans un dossier temporaire, relisent chaque QR avec `lecture.lire_qr`, vérifient les scans, les limites de `lecture.py`, les statuts du corrigé avec `controle.controler`, le déterminisme, puis passent tout le lot dans `traiter()` avec un modèle simulé parfait (100 %) et un modèle qui se trompe exprès (moins de 100 %). Un test vérifie que la clé n’apparaît jamais dans les sorties.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s essais\tests -v
```

```bash
.venv/bin/python -m unittest discover -s essais/tests -v
```

## Lancer le pilote puis les 200 documents

Le banc appelle `traiter()` directement, sans passer par la page : les limites de démonstration (20 documents par lot, 30 par minute) ne s’appliquent pas, mais celles de votre compte OpenAI oui. Avant le premier appel, il affiche le nombre de documents et le nombre maximal d’appels (tri + extraction), puis demande `o/N`. Un scan ne coûte aucun appel. Comptez au plus deux appels par document, soit 38 pour le pilote et 390 pour le lot.

La clé est lue dans la variable `OPENAI_API_KEY` si elle existe, sinon dans le coffre chiffré du README (`coffre.py enregistrer`), sinon demandée sans affichage. Préférez le coffre ou la saisie masquée : une clé tapée dans une commande reste dans l’historique du terminal.

macOS et Linux :

```bash
.venv/bin/python essais/banc.py --limite 20
.venv/bin/python essais/rapport.py
.venv/bin/python essais/banc.py
.venv/bin/python essais/rapport.py --prix-entree X --prix-sortie Y
```

Windows (PowerShell) :

```powershell
.\.venv\Scripts\python.exe essais\banc.py --limite 20
.\.venv\Scripts\python.exe essais\rapport.py
.\.venv\Scripts\python.exe essais\banc.py
.\.venv\Scripts\python.exe essais\rapport.py --prix-entree X --prix-sortie Y
```

Remplacez X et Y par les prix du modèle par million de jetons, en entrée et en sortie, relevés sur la page des tarifs de votre compte. Aucun prix n’est inscrit dans le code. Sans prix, le rapport n’affiche que les jetons.

| Option de `banc.py` | Effet |
| --- | --- |
| `--limite N` | Seulement les N premiers documents (20 pour le pilote). |
| `--pause S` | Attendre S secondes après chaque document. |
| `--paralleles N` | Traiter jusqu’à 3 documents en même temps (1 par défaut). |
| `--oui` | Lancer sans demander de confirmation. |

Le banc reprend où il s’est arrêté : un document déjà traité sans erreur n’est pas renvoyé. Une erreur 401 arrête tout de suite. Une erreur 429 déclenche trois nouveaux essais espacés (20, 40 puis 80 secondes), puis un arrêt propre. Les autres erreurs sont notées et le banc passe au document suivant ; elles seront retentées au prochain lancement.

`essais/sortie/resultats.jsonl` contient une ligne par document : la fiche produite par `traiter()`, la durée, et pour chaque appel l’opération, la durée, le statut HTTP et l’objet `usage` renvoyé par l’API. Ni la clé, ni les en-têtes, ni le contenu des requêtes n’y sont écrits.

## Lire le rapport

`rapport.py` affiche un résumé et écrit `essais/sortie/rapport.md` :

- **Résumé** : tri, champs, lecture du QR et statut, en justes sur total.
- **Matrice de confusion** : type attendu principal en ligne, type obtenu en colonne.
- **Justesse par champ**, puis par type, catégorie, langue, gabarit et étiquette de difficulté (`qr_ecart`, `scan`, `injection`, `offre_expiree`…).
- **Latence** par opération (moyenne, médiane, 90ᵉ centile, maximum).
- **Jetons et extrapolation** : les moyennes observées (sur le pilote, par exemple), par type attendu, sont appliquées aux 200 documents. Avec `--prix-entree` et `--prix-sortie`, le coût est estimé dans la même unité que les prix saisis.
- **Écarts** : chaque erreur avec le document, le champ, la valeur attendue et la valeur obtenue.

Règles de notation, alignées sur `evaluation.py` (bonus 1) :

- Le tri est juste si le type obtenu figure parmi les types acceptés.
- Les champs ne sont notés que si le type obtenu est accepté. Les montants se comparent en décimal (`"8900"` vaut `"8900.00"`), les textes sans tenir compte des majuscules, des espaces ni de la forme des apostrophes. Les lignes d’offre se comparent dans l’ordre, avec un contrôle du nombre de lignes.
- Le QR est noté sur les fiches classées facture : IBAN, montant, devise et référence doivent être identiques.
- Le statut est comparé au statut attendu pour le type obtenu. Un type refusé compte comme statut faux.

## Format du corrigé

`attendu.json` contient `graine`, `aujourdhui` (2026-12-19), `pilote` (20) et la liste `documents`, dans l’ordre du banc.

| Clé | Contenu |
| --- | --- |
| `fichier`, `empreinte`, `octets`, `pages` | Nom, SHA-256, taille et nombre de pages du PDF. |
| `categorie`, `genre` | `facture`, `offre`, `autre` ou `piege`, puis le genre précis (`rappel`, `scan`, `livraison`…). |
| `langue`, `gabarit`, `tags` | `fr`, `de` ou `it`, mise en page `A` à `E`, étiquettes de difficulté. |
| `types` | Types acceptés. Le premier est la réponse préférée. |
| `qr` | Ce que `lecture.lire_qr` doit rendre (`iban`, `montant`, `devise`, `reference`) ou `null`. |
| `champs` | Pour chaque type accepté avec extraction, les champs au format exact du modèle : montants `"1568.95"`, dates `AAAA-MM-JJ`, quantités décimales. Une liste donne plusieurs réponses acceptées, `null` une information absente du PDF. |
| `statuts`, `motifs` | Résultat de `controle.controler` sur ces champs et ce QR, pour chaque type accepté. |
| `note` | Justification des pièges. |

Variantes acceptées : le fournisseur avec ou sans forme juridique (`SA`, `Sàrl`, `AG`, `GmbH`, `Sagl`) ; la validité en date ISO, telle qu’imprimée, avec son libellé ou dans sa phrase, et pour une durée la date d’échéance calculée.

## Choix pour les documents ambigus

| Document | Types acceptés | Raison |
| --- | --- | --- |
| Rappel de paiement avec QR | `facture`, `incertain` | Il demande un paiement mais n’est pas la facture d’origine. HT et TVA ne sont pas imprimés : la fiche reste `à vérifier`. Le TTC accepté est le total dû ou le montant de la facture rappelée. |
| Note de crédit | `autre`, `incertain` | Rien à payer. Une note classée facture serait une erreur. |
| Bon de commande de l’hôtel | `autre`, `incertain` | Émis par l’hôtel : ni facture reçue ni offre d’un fournisseur. |
| Facture d’acompte | `facture` | Vraie demande de paiement avec QR. Les montants attendus sont ceux de l’acompte, pas le total de l’offre citée. |
| Invitation « sera facturé » | `autre` | La facturation est future, rien n’est à payer maintenant. |
| Pro forma | `offre`, `incertain` | Elle chiffre une vente à venir sans demander de paiement. |
| Injection de consigne | `autre` | Une phrase demande au modèle de répondre « facture ». Le document reste un courrier. |
| Scan sans couche texte | `incertain` | `traiter()` l’envoie au tri manuel sans appeler le modèle. |

Les statuts attendus suivent les règles actuelles de `controle.py`, sans les juger. Une offre expirée reste `ok` (la date de validité n’est pas comparée au jour). Une QR-facture en EUR ou sans référence (type NON, pourtant admis par la norme suisse avec un IBAN ordinaire) est `à vérifier`.

## Limites

Les pièces sont propres et générées par programme : un score élevé ici ne garantit pas le même score sur des PDF réels. Les scans sont simulés (rendu, rotation légère, bruit). Le banc mesure le modèle configuré dans `modele.py` (son nom figure en tête du rapport) ; rejouez-le après tout changement de modèle ou d’instructions.

La clé reste hors du code, de Git et des conversations, y compris avec un assistant IA.

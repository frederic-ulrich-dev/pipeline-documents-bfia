# Réponses de référence (bonus 1, issue #3)

`references.json` contient les réponses attendues, relevées à la main sur trois PDF du cours. Le test de justesse compare chaque champ lu par le modèle à ces valeurs. Le test de stabilité relit dix fois le document nommé dans `stabilite`.

## Remplir le fichier

Ouvrez chaque PDF et remplacez chaque `"À REMPLIR"` par ce qui est **imprimé** sur le document. Tant qu’il en reste un, le bouton refuse de lancer le test et n’engage aucun appel.

| Champ | Format | Exemple |
| --- | --- | --- |
| `statut` | Résultat attendu du contrôle : `"ok"` ou `"à vérifier"` | `"à vérifier"` |
| `qr.montant` | Montant du QR-facture, point décimal, sans apostrophe | `"1250.00"` |
| `fournisseur`, `numero` | Texte comme imprimé. Majuscules, espaces et apostrophes ne comptent pas. | `"Exemple SA"` |
| `date` | Date d’émission au format `AAAA-MM-JJ` | `"2026-12-01"` |
| `ht`, `tva`, `ttc` | Montants du corps de la facture, deux décimales | `"100.00"` |
| `validite` | Liste des réponses acceptées | `["2027-01-31", "31.01.2027"]` |
| `lignes` | Une entrée par ligne de l’offre, dans l’ordre. Exclure sous-totaux, TVA et total. | voir ci-dessous |

```json
{"designation": "Article", "quantite": "1", "prix": "100.00"}
```

- `null` (sans guillemets) signifie que l’information est **absente** du PDF. Une lecture qui invente une valeur est alors comptée fausse.
- Une **liste** donne plusieurs réponses acceptées, pour n’importe quel champ.
- Ne modifiez pas `empreinte` ni `type`. L’empreinte garantit que le test lit bien le PDF du cours, même si un autre fichier porte le même nom.

## Le cas du 05

Le QR et le TTC sont comparés chacun à leur propre référence. Une lecture fidèle relève les deux montants différents et obtient tous ses points. Le `statut` attendu vérifie que la fiche reste signalée.

## Changer de document

Calculez l’empreinte du nouveau PDF, puis remplacez le nom, l’empreinte, le type et les champs.

```bash
.venv/bin/python evaluation.py --empreinte essais/lot/03-rechnung-kaffee.pdf
```

`.venv/bin/python evaluation.py` affiche le plan du test, sans appel au modèle.

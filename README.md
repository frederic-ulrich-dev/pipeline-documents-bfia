# pipeline-documents-bfia
Exercice BFIA, module 2 — Tri, extraction et contrôle de documents PDF.

## Documents de test supplémentaires

Le dossier `documents/` contient des PDF **fictifs** générés pour tester l'application, en plus des 8 PDF fournis.

- `documents/individuels/` : 12 documents, `doc_09.pdf` à `doc_20.pdf` (6 factures avec QR-facture, 3 offres ou devis, 3 autres documents : courrier, rappel de paiement, confirmation de réservation). Les noms de fichiers ne révèlent pas le type.
- `documents/lots/` : 3 PDF qui contiennent chacun plusieurs documents à la suite.
  - `lot_A_factures.pdf` : 3 factures sur 4 pages (une facture fait deux pages, avec le QR sur la deuxième) ;
  - `lot_B_offres.pdf` : 3 offres ou devis ;
  - `lot_C_mixte.pdf` : une facture, une lettre de client, une offre, une facture sans QR.
- `documents/reponses.json` : les bonnes réponses pour chaque document (tri attendu, champs, contenu du QR, statut attendu « ok » ou « à vérifier » et pourquoi). Pour les lots, il indique aussi les pages de chaque document. C'est le jeu de référence du bonus 1.

Pièges prévus pour le contrôle : un montant de QR aux chiffres inversés (`doc_11`), un QR sans montant (`doc_12`), un total TTC mal calculé (`doc_13`), une offre sans validité (`doc_17`), un rappel de paiement avec QR (`doc_19`), un IBAN dans le texte différent de celui du QR (lot A), une facture sans QR (lot C).

Les totaux TTC sont arrondis à 5 centimes, comme sur une vraie facture suisse : prévoir une tolérance de 0.05 CHF quand on compare HT + TVA au TTC.

Pour regénérer les documents :

```bash
pip install -r generateur/requirements.txt
python generateur/generer_documents.py
```

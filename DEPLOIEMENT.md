# Déployer la boîte de réception avec Docker et Nginx

La boîte de réception tourne dans deux conteneurs. **Python** exécute `app.py` sans modification. **Nginx** reçoit le navigateur et transmet les requêtes à Python. Un seul port est publié, et seulement sur la machine elle-même.

```text
Navigateur ──► 127.0.0.1:8080 ──► Nginx (conteneur nginx) ──► 127.0.0.1:8000 ──► app.py (conteneur app)
                                    même espace réseau que l'app
```

| Fichier | Rôle |
| --- | --- |
| `Dockerfile` | Image Python 3.12 avec `requirements.txt`, le code, `interface/` et `references/references.json` (test de justesse). Utilisateur sans droits, contrôle de santé sur `/`. |
| `.dockerignore` | Exclut `.git`, `.venv`, les PDF, les ZIP, les tests et `.env*` de l’image. |
| `compose.yaml` | Les deux services, disque en lecture seule, aucun privilège, redémarrage automatique. |
| `deploy/nginx.conf` | Frontal : noms autorisés, contrôle d’origine, taille des envois, délais. |

## Pourquoi Nginx partage le réseau de l’app

`app.py` écoute sur `127.0.0.1` et n’accepte que l’hôte `localhost:8000` avec une origine identique. Ces deux contrôles protègent la clé OpenAI contre une page malveillante (CSRF et DNS rebinding). Avec `network_mode: service:app`, Nginx joint Python sur `127.0.0.1:8000` sans que le code de l’application change.

Nginx refait les deux contrôles pour l’adresse affichée dans le navigateur :

1. Un nom absent de `server_name` est coupé sans réponse (`444`).
2. Une origine différente de l’hôte demandé est transmise comme « refusée », et Python répond `403`.
3. Une requête acceptée est présentée à Python comme venant de `localhost:8000`.

Les délais suivent ceux de l’application : 160 s côté Nginx pour une lecture de 2 × 60 s au plus, la page abandonnant à 150 s. Les envois sont limités à 9 Mo, pour 8 Mo par PDF ou ZIP dans `app.py`.

## Lancer

Depuis la racine du dépôt, avec Docker et Docker Compose.

```bash
docker compose up -d --build
docker compose ps        # app doit être « healthy », nginx « Up »
```

Ouvrez <http://localhost:8080>. Un autre port se choisit avec `PORT_PUBLIC=8090 docker compose up -d`. Pour arrêter : `docker compose down`.

Après un `git pull`, relancez `docker compose up -d --build` pour reconstruire l’image.

**Toujours relancer toute la pile** (`docker compose up -d`), jamais le seul service `app` (`--force-recreate app`). Nginx partage le réseau de l’app : si l’app est recréée seule, Nginx perd son réseau et la page ne répond plus. Un `docker compose up -d` complet répare tout. Vérifié sur le Mac mini.

### Avec la clé OpenAI enregistrée sur le serveur

Sur la machine qui fait tourner Docker, enregistrez la clé une fois (`python coffre.py enregistrer`, voir le README). Lancez ensuite avec le fichier complémentaire :

```bash
docker compose -f compose.yaml -f compose.cle.yaml up -d --build
```

Le coffre et la clé maître sont montés en lecture seule dans `/run/secrets`, jamais copiés dans l’image. Si la clé maître est ailleurs que dans `~/.config/boite-reception/cle-maitre`, indiquez son chemin dans `CLE_MAITRE=…`.

### Consommation dans le conteneur

Le journal des jetons et des coûts vit dans le volume Docker `donnees`, monté sur `/donnees`. C’est le seul endroit où l’application écrit, et il survit aux reconstructions. Les commandes passent par le conteneur :

```bash
docker compose exec app python consommation.py tarif --modele gpt-6-luna --entree … --cache … --sortie … --devise USD --source https://…
docker compose exec app python consommation.py rapport
```

## Utiliser un serveur à distance par SSH

Le port reste fermé au réseau. Depuis votre ordinateur, ouvrez un tunnel vers le serveur puis utilisez l’adresse locale.

```bash
ssh -N -L 8080:127.0.0.1:8080 serveur
```

<http://localhost:8080> reste un contexte sécurisé pour le navigateur. C’est nécessaire au calcul d’empreinte du test de justesse (`crypto.subtle`), indisponible sur une adresse `http://` qui n’est pas `localhost`.

## Avant toute exposition sur Internet

Ce déploiement reste privé. Avec `compose.cle.yaml`, chaque visiteur dépense la clé du serveur. La page reçoit aussi une clé OpenAI personnelle et des PDF avec des coordonnées de paiement. Une adresse publique demanderait au minimum le HTTPS, une authentification devant Nginx et l’ajout du nom dans `server_name`, après accord de l’équipe.

## Vérifié

Sur un Mac mini (Docker Desktop, arm64), à travers un tunnel SSH :

- page, ressources et fichier non public (`/app.py` → 404) ;
- aperçu du 05 (QR 2932.65), import du ZIP du cours (8 PDF), traitement sans clé refusé (401) ;
- hôte étranger coupé, origine étrangère ou absente refusée (403), envoi de 10 Mo refusé (413) ;
- en-têtes de sécurité de l’application conservés, version de Nginx masquée ;
- import et lecture locale dans Chrome ;
- plan du test de justesse et de stabilité (`/api/evaluation`) prêt dans le conteneur, bilan calculé à travers Nginx.
- avec `compose.cle.yaml` et une fausse clé : coffre lisible dans le conteneur (`/api/session` → `enregistree`), traitement envoyé avec la clé du coffre (OpenAI répond 401 « clé refusée », comme prévu), chemin `~` de la clé maître bien résolu.

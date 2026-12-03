# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**Groupe :** G1 5IA  ·  **Membres :** Aya Haffari  ·  **Date :** 28/11/2026

---

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```

Hello from Docker!
Client : 29.9.3 Server : 29.9.3
```

Dernière ligne de `python -m pytest` après la mise en place :

```
5 failed, 33 passed
```

(Les 5 échecs venaient des parties Docker du TP, pas encore faites à ce moment-là.)

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   L'image est le modèle figé (code + bibliothèques, en lecture seule), comme une recette ou un moule. Le conteneur est une instance en cours d'exécution créée à partir de l'image ; on peut en lancer plusieurs depuis la même image.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Chaque instruction du Dockerfile est une couche mise en cache. Les bibliothèques changent rarement et leur installation est longue, le code change souvent. En les mettant d'abord, une modification du code ne refait que les dernières couches et pas le `pip install`.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   Un modèle sauvegardé avec une version de scikit-learn ne se recharge de façon fiable qu'avec la même version. Épingler `==1.8.0` garantit que l'image reconstruira toujours le même environnement que celui de l'entraînement ; avec `>=`, un rebuild pourrait installer une version plus récente et casser le chargement du modèle.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   Ce sont des outils de développement (suivi d'expériences, versionnage des données, tests). L'API n'en a pas besoin pour répondre : les laisser dehors rend l'image plus petite, plus rapide à construire et avec moins de surface d'attaque.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

FROM python:3.11-slim

WORKDIR /app

# Les bibliothèques d'abord : cette étape lente reste en cache tant que requirements-docker.txt ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# Le code ensuite : il change souvent, donc il vient après
COPY maintai ./maintai
COPY ui ./ui

# Le modèle et les données arrivent au lancement, par des volumes
ENV MAINTAI_MODELS_DIR=/app/models
ENV MAINTAI_DATA_PATH=/app/data/sensors.csv

EXPOSE 8000
# 0.0.0.0 : écouter sur toutes les adresses, sinon l'API serait injoignable depuis le PC
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Build | Durée | Taille de l'image (`docker images`) |
|---|---|---|
| premier build (sans cache, mesuré après coup) | 167 s | 1.13 GB sur disque (259 MB de contenu) |
| après une modification de `maintai/predict.py` | 6 s | 1.13 GB sur disque (259 MB de contenu) |

Que signifie `CACHED` dans le journal du second build ?

Docker a reconnu que l'instruction et les fichiers qu'elle utilise n'avaient pas changé depuis le build précédent : il réutilise la couche déjà construite au lieu de la refaire. Ici `FROM`, `COPY requirements-docker.txt` et surtout `pip install` étaient `CACHED` ; seule la copie du code modifié a été refaite, d'où 6 s.

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` :

```
docker run -d --name maintai-api -p 8000:8000 --env-file .env -v "$PWD\models:/app/models:ro" maintai:0.4.0
```

| Essai | Réponse |
|---|---|
| `GET /health` | 200 : `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict` sans clé | 401 (clé API manquante) |
| `POST /v1/predict` avec la clé | 200 : probabilité de panne 0.9553 |

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

Le conteneur démarre mais l'API n'a pas de modèle : `/health` indique que le modèle n'est pas chargé (`model_loaded` à `false`) et `/v1/predict` répond une erreur 503 (service indisponible). C'est normal : le modèle n'est pas dans l'image (il est exclu par `.dockerignore`), il arrive uniquement par le volume.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

Les logs montrent uvicorn qui écoute sur `http://127.0.0.1:8000`, mais `http://localhost:8002/health` ne répond pas depuis le PC (connexion coupée / réponse vide). Dans le conteneur, `127.0.0.1` désigne le conteneur lui-même : le serveur n'accepte que les connexions venant de l'intérieur, donc la redirection de port ne peut pas l'atteindre. Il faut `--host 0.0.0.0` pour écouter sur toutes les adresses.

## 5. Sprint 2 : Docker Compose

Votre `compose.yaml` :

```yaml
# MaintAI en deux conteneurs : l'API et l'interface Streamlit.
# Lancer : docker compose up --build      Arrêter : docker compose down

services:
  api:
    build: .
    image: maintai:0.4.0
    env_file: .env                     # MAINTAI_API_KEY, comme au TP2
    ports:
      - "8000:8000"                    # PC:conteneur
    volumes:
      - ./models:/app/models:ro        # le modèle vient du PC, en lecture seule

  ui:
    image: maintai:0.4.0               # la même image que l'API, avec une autre commande
    command: ["python", "-m", "streamlit", "run", "ui/app.py",
              "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      MAINTAI_API_URL: http://api:8000 # l'API vue depuis ce conteneur : le nom du service
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro            # les données du PC, en lecture seule
    depends_on:
      - api
```

Sortie de `docker compose ps` :

```
NAME        IMAGE           COMMAND                  SERVICE   CREATED          STATUS          PORTS
tp6-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       33 seconds ago   Up 31 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
tp6-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        32 seconds ago   Up 31 seconds   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

`http://api:8000`. Elle vient de la variable d'environnement `MAINTAI_API_URL`, définie dans `compose.yaml` pour le service `ui` et lue par `ui/app.py` avec `os.getenv("MAINTAI_API_URL", "http://localhost:8000")`. Capture : `capture_ui.png` (prédiction à 95 %, alerte au-dessus du seuil 0.3).

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
--- exec ui -> http://api:8000/health
{"status":"ok","model_loaded":true}
--- exec ui -> http://localhost:8000/health
httpx.ConnectError: [Errno 111] Connection refused
```

Dans le réseau Compose, chaque service est joignable par son nom (`api`). `localhost`, lui, désigne le conteneur `ui` lui-même, dans lequel aucune API n'écoute : la connexion est refusée.

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
38 passed, 4 warnings in 78.74s (0:01:18)
```

## 6. Décision : l'ADR 005

Dans `docs/adr/005-image-docker.md`. Résumez ici votre décision en deux phrases :

L'image ne contient que le code et ses bibliothèques ; le modèle (volume en lecture seule), les données (volume) et la clé API (`--env-file`) arrivent au lancement, car ils changent plus vite que le code ou sont secrets. Le `.dockerignore` exclut `data/`, `models/`, `.env`, `mlflow.db`, `mlruns/`, `.dvc/`, `.venv/`, `.git/` et `tests/` pour garder l'image légère et sans secret.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   Dans l'image (au build) : l'interpréteur Python (`FROM python:3.11-slim`), les bibliothèques (`pip install -r requirements-docker.txt`), le code `maintai/` et `ui/` (`COPY`). Au lancement : le modèle (volume `-v ./models:/app/models:ro`), les données (volume `./data:/app/data:ro`), la clé API et la configuration (`--env-file .env` / `env_file`), l'URL de l'API pour l'interface (`environment: MAINTAI_API_URL`).
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image se partage (registre, collègues) et ses couches sont lisibles avec `docker history` : un secret dedans serait exposé à tous ceux qui ont l'image, et ne pourrait pas être changé sans reconstruire. Passée au lancement, la clé reste sur la machine qui exécute le conteneur et peut changer à tout moment.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   Aux versions du code (Git), des données et du modèle (DVC) et des expériences (MLflow), Docker ajoute l'environnement d'exécution : même version de Python et de scikit-learn, même système, partout. On livre un modèle qui tourne à l'identique sur n'importe quelle machine, au lieu de « ça marche chez moi ».

## 8. Le rendu Git

- Lien de la pull request : https://github.com/Sabrineloksairi/app-intelligente/pull/6
- Le tag `tp6` existe sur GitHub : oui
- `git status` avant le commit : `.env`, `models/` ou `data/*.csv` apparaissaient-ils ? non (exclus du dépôt)
- Relecture de mon dossier `tp/tp6/haffari` par Sabrine (approuvée) : « Relecture de tp/tp6/haffari : 38 passed sur mon PC (dataset + train + pytest). docker build puis docker compose up : haffari-api-1 et haffari-ui-1 Up (ports 8000 et 8501), interface sur http://localhost:8501 avec l'URL http://api:8000 et une prédiction affichée, puis docker compose down. git status propre : aucun .env, modèle ni CSV ajouté. ADR 005 et compte rendu présents. »
- Ma relecture de `tp/tp6/loksairi` (approuvée) : « Relecture de tp/tp6/loksairi : 38 passed sur mon PC (dataset + train + pytest). docker build puis docker compose up : api et ui Up, /health 200 avec model_loaded true, /v1/predict 401 sans clé, 422 avec le relevé invalide de releve.json (temperature_c à 500), interface sur http://localhost:8501 avec l'URL http://api:8000 et une prédiction affichée (95 %, alerte au-dessus du seuil 0.3). Aucun .env, modèle ni CSV dans le dossier (seulement des .gitkeep), ADR 005 et compte rendu présents. »

## 9. Ce qui reste flou

Je dois encore m'entraîner à décider quoi mettre dans l'image ou dans un volume pour un cas nouveau, et à lire un `docker history` pour vérifier qu'aucun secret ne s'y trouve. Je ne maîtrise pas encore les healthchecks et l'ordre de démarrage dans Compose (`depends_on` n'attend pas que l'API soit prête).

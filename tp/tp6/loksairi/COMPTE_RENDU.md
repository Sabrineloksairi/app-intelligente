# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**Groupe :** Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais  ·  **Rédigé par :** Sabrine Loksairi  ·  **Date :** 29/11/2026

---

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```
Hello from Docker!

Client:
 Version:           29.9.3
 OS/Arch:           windows/amd64
Server: Docker Desktop 4.99.0 (245822)
 Engine:
  Version:          29.9.3
  OS/Arch:          linux/amd64
```

Le client tourne sous Windows, mais le moteur (Server) tourne sous Linux : Docker Desktop fait tourner les conteneurs Linux dans WSL.

Dernière ligne de `python -m pytest` après la mise en place :

```
================== 5 failed, 33 passed, 4 warnings in 13.11s ===================
```

Les 5 échecs sont dans `tests/test_docker.py` : ces tests lisent le `Dockerfile`, `.dockerignore`, `compose.yaml` et `ui/app.py`, qui ne sont pas encore écrits. Ils ne lancent pas Docker.

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   Une **image** est le résultat figé et nommé de la recette (`maintai:0.4.0`) : le système, Python, les bibliothèques et le code. Un **conteneur** est une copie de cette image qui tourne, isolée, avec ses propres fichiers et son propre réseau. Une même image peut lancer plusieurs conteneurs : ici, l'API et l'interface.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Chaque instruction crée une couche, et Docker réutilise les couches jusqu'à la première qui change. Les bibliothèques sont longues à installer et changent rarement, alors que le code change souvent. En les installant avant de copier le code, une modification du code ne relance pas `pip install`.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   Le modèle a été écrit avec scikit-learn 1.8.0. Avec `>=1.5`, pip installerait la dernière version (1.9.1), et le modèle déclencherait l'`InconsistentVersionWarning` vu au TP4, avec un risque de résultats faux. Figer la version garantit que l'image relit le modèle avec la version qui l'a écrit.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   L'image sert à **faire tourner** l'API et l'interface. On n'y entraîne pas de modèle (MLflow), on n'y versionne pas de données (DVC) et on n'y lance pas de tests (pytest). Les ajouter alourdirait l'image et rallongerait le build sans rien apporter au service.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .

# 1. L'image de départ : la même version de Python que sur nos PC, en version légère
FROM python:3.11-slim

# 2. Le dossier de travail dans l'image
WORKDIR /app

# 3. Les bibliothèques d'abord : cette étape lente reste en cache tant que la liste ne change pas
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

# 4. Le code ensuite : il change souvent, seule cette couche est reconstruite
COPY maintai ./maintai
COPY ui ./ui

# 5. Où trouver le modèle et les données : ils arrivent au lancement, par des volumes
ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv

# 6. L'API écoute sur toutes les adresses du conteneur, port 8000
EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Après le `Dockerfile` et `.dockerignore`, `python -m pytest` donne `2 failed, 36 passed` : trois des cinq tests Docker passent. Les deux autres concernent `compose.yaml` et `ui/app.py` (sprint 2).

| Build | Durée | Taille de l'image (`docker images`) |
|---|---|---|
| premier build | 447,6 s (environ 7 min 30), dont 373,5 s pour `RUN pip install` | 1.13GB |
| après une modification de `maintai/predict.py` | 1,7 s | 1.13GB |

Que signifie `CACHED` dans le journal du second build ?

Docker a **réutilisé** la couche déjà construite au lieu de la refaire. Les étapes `WORKDIR`, `COPY requirements-docker.txt` et `RUN pip install` sont marquées `CACHED`, car rien n'a changé avant elles. Seules `COPY maintai` (le fichier modifié) et `COPY ui`, qui vient après, sont reconstruites. C'est pour cela que le second build ne prend que 1,7 s au lieu de 447,6 s, et que la taille de l'image reste la même.

Le cache dépend du **contenu** des fichiers, pas de leur date : en reconstruisant avec un `predict.py` identique à un build précédent, même `COPY maintai` était marqué `CACHED`. Il a fallu ajouter une ligne différente pour que Docker reconstruise cette couche.

![Build et docker images](captures/01_docker_build_images.png)

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` :

```
docker run -d --name maintai-api -p 8000:8000 --env-file .env -v "${PWD}\models:/app/models:ro" maintai:0.4.0
```

| Essai | Réponse |
|---|---|
| `GET /health` | 200 : `{"status":"ok","model_loaded":true}` |
| `POST /v1/predict` sans clé | 401 : `{"detail":"Clé API absente ou invalide"}` |
| `POST /v1/predict` avec la clé | 200 : `{"failure_probability":0.9553,"alert":true,"threshold":0.3,...}` |

![Prédiction de l'API dans le conteneur](captures/02_conteneur_prediction.png)

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

`/health` répond `{"status":"ok","model_loaded":false}`, et `/v1/predict`, même avec la bonne clé, répond **503** : `Modèle non chargé`. L'image ne contient pas le modèle : `.dockerignore` exclut `models/`. Sans le volume, le dossier `/app/models` du conteneur est vide. L'API démarre, mais elle n'a rien à charger.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

`docker logs test` affiche que tout va bien : `Uvicorn running on http://127.0.0.1:8000`. Pourtant, `http://localhost:8002/health` ne répond pas : la connexion est coupée (`Connection reset by peer`, ou « La page ne fonctionne pas » dans le navigateur). Dans un conteneur, `127.0.0.1` veut dire « ce conteneur seulement ». Docker transmet la requête du PC à l'interface réseau du conteneur, où personne n'écoute. Il faut écouter sur toutes les adresses, avec `--host 0.0.0.0`.

## 5. Sprint 2 : Docker Compose

Votre `compose.yaml` :

```yaml
services:
  api:
    build: .
    image: maintai:0.4.0
    env_file: .env
    ports:
      - "8000:8000"
    volumes:
      - ./models:/app/models:ro

  ui:
    image: maintai:0.4.0
    command: ["python", "-m", "streamlit", "run", "ui/app.py",
              "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
    environment:
      MAINTAI_API_URL: http://api:8000
    ports:
      - "8501:8501"
    volumes:
      - ./data:/app/data:ro
    depends_on:
      - api
```

Et la ligne modifiée dans `ui/app.py` :

```python
url = st.text_input("URL de l'API", os.getenv("MAINTAI_API_URL", "http://localhost:8000"))
```

Sortie de `docker compose ps` :

```
NAME             IMAGE           COMMAND                  SERVICE   CREATED         STATUS         PORTS
loksairi-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       4 seconds ago   Up 4 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
loksairi-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        4 seconds ago   Up 3 seconds   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

Les deux services utilisent la même image `maintai:0.4.0`, avec deux commandes différentes. Compose nomme les conteneurs d'après le dossier du projet (`loksairi`).

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

Elle affiche `http://api:8000`. Elle vient de la variable d'environnement `MAINTAI_API_URL`, définie pour le service `ui` dans `compose.yaml`, et lue par `os.getenv` dans `ui/app.py`. Sans cette variable, l'interface affiche toujours `http://localhost:8000`, comme au TP3. Avec la clé, l'onglet « Prédiction » affiche `Probabilité de panne : 95 %` et l'alerte.

![Prédiction dans l'interface lancée par Compose](captures/03_compose_interface_prediction.png)

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
> docker compose exec ui python -c "import httpx; print(httpx.get('http://api:8000/health').text)"
{"status":"ok","model_loaded":true}

> docker compose exec ui python -c "import httpx; print(httpx.get('http://localhost:8000/health').text)"
httpx.ConnectError: [Errno 111] Connection refused
```

Dans le conteneur `ui`, `localhost` désigne le conteneur `ui` lui-même, où rien n'écoute sur le port 8000. Mon navigateur, lui, tourne sur le PC, où le port 8000 est publié par le conteneur `api`. Entre conteneurs, Compose crée un réseau commun où chaque service se joint **par son nom** : `api`.

`docker compose down` supprime les deux conteneurs et le réseau créé par Compose (`loksairi_default`). Elle ne supprime ni l'image `maintai:0.4.0`, ni les dossiers `models/` et `data/` du PC, qui étaient seulement montés.

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
======================= 38 passed, 4 warnings in 12.14s ========================
```

![38 tests réussis](captures/04_pytest_38_passed.png)

## 6. Décision : l'ADR 005

Dans `docs/adr/005-image-docker.md`. Le modèle n'est **pas** dans l'image : il arrive par un volume en lecture seule, pour déployer un nouveau modèle sans reconstruire l'image, au prix d'un volume à ne pas oublier (sinon 503). `.dockerignore` laisse dehors les données, le modèle, le secret `.env`, MLflow, DVC et l'environnement local, pour garder une image légère, partageable et sans secret.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   **Dans l'image** : le système Linux et Python 3.11 (`FROM`), les bibliothèques aux versions figées (`RUN pip install`), le code de `maintai/` et `ui/` (`COPY`). **Au lancement** : le modèle (volume `./models:/app/models:ro`), les données (volume `./data:/app/data:ro`), la clé API et les origines CORS (`--env-file .env` ou `env_file:`), l'adresse de l'API pour l'interface (`environment:`).
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image se copie, se partage et se publie sur un registre. Toute personne qui a l'image pourrait y lire la clé, et la changer obligerait à reconstruire et redistribuer l'image. Passée au lancement, la clé reste sur la machine qui fait tourner le conteneur, et chaque environnement peut avoir la sienne.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   Au code, au modèle et aux versions exactes, Docker ajoute **tout l'environnement d'exécution** : le système, la version de Python et les bibliothèques déjà installées, ainsi que la commande de lancement. Le serveur n'a plus besoin de `.venv` ni de six minutes d'installation : il lui faut seulement Docker, l'image, le dossier du modèle et un `.env`.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/Sabrineloksairi/app-intelligente/pull/6
- Le tag `tp6` existe sur GitHub : oui, créé sur `main` juste après la fusion de la pull request #6
- `git status` avant le commit : `.env`, `models/` ou `data/*.csv` apparaissaient-ils ? non
- Relecture : Aya Haffari a relu `tp/tp6/loksairi/` et approuvé la pull request #6. Son commentaire : « Relecture de tp/tp6/loksairi : 38 passed sur mon PC (dataset + train + pytest). docker build puis docker compose up : api et ui Up, /health 200 avec model_loaded true, /v1/predict 401 sans clé, 422 avec le relevé invalide de releve.json (temperature_c à 500), interface sur http://localhost:8501 avec l'URL http://api:8000 et une prédiction affichée (95 %, alerte au-dessus du seuil 0.3). Aucun .env, modèle ni CSV dans le dossier (seulement des .gitkeep), ADR 005 et compte rendu présents. »
- J'ai relu à mon tour `tp/tp6/haffari/` (dossier d'Aya) sur la même branche.

## 9. Ce qui reste flou

Je me demande comment publier l'image sur un registre (Docker Hub ou celui de GitHub) et la déployer sur un vrai serveur. Je dois aussi comprendre comment gérer la clé API en production, sans fichier `.env` posé sur le serveur.

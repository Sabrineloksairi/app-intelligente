# Compte rendu · TP6 : conteneuriser MaintAI (Docker, Docker Compose)

**YASSER RAIS** · Heure: 11:25am ·  **Date :** 26/11/2026

## 1. Mise en place (dans `TP/TP6`)

Sortie de `docker run hello-world` (première ligne) et de `docker version` (lignes Client et Server) :

```
Hello from Docker!

Client:  Version 29.9.3
Server: Docker Desktop 4.100.1 (247138)
 Engine: Version 29.9.3   OS/Arch linux/amd64
```

Dernière ligne de `python -m pytest` après la mise en place :

```
38 passed, 4 warnings in 19.68s
```

## 2. Image et conteneur (pendant le premier build)

1. Quelle différence entre une image et un conteneur ?
   Une **image** est un modèle figé, en lecture seule : un système de fichiers en couches (Python, bibliothèques, code) accompagné d'une commande de démarrage. Un **conteneur** est une image en cours d'exécution : un processus isolé, doté de sa propre couche modifiable, de son réseau et de ses volumes. On construit l'image une seule fois (`docker build`) et on peut en lancer autant de conteneurs qu'on veut (`docker run`), comme on crée plusieurs objets à partir d'une même classe.
2. Pourquoi `COPY requirements-docker.txt` est-il placé avant `COPY maintai` ?
   Docker garde chaque instruction en cache et la réutilise tant que les fichiers qu'elle copie n'ont pas changé. L'étape la plus longue est `pip install`, alors que la liste des bibliothèques bouge rarement. En copiant d'abord `requirements-docker.txt` seul, une modification du code n'invalide que `COPY maintai` et les étapes suivantes : `pip install` reste en cache, et le build passe de 69 s à 3 s.
3. Pourquoi `requirements-docker.txt` contient-il `scikit-learn==1.8.0` et pas `scikit-learn>=1.5` ?
   `model.joblib` a été produit par scikit-learn 1.8.0 (comme l'indique `model_info.json`), et un fichier pickle/joblib n'est fiable qu'avec la version qui l'a écrit. Avec `>=1.5`, un futur build pourrait installer une autre version : le chargement afficherait un avertissement, échouerait, ou donnerait d'autres prédictions. En figeant la version, l'image reste reproductible et compatible avec le modèle.
4. Pourquoi ni `mlflow`, ni `dvc`, ni `pytest` dans l'image ?
   L'image ne sert qu'à **faire tourner** le modèle, via l'API et l'interface. On n'y entraîne rien, on n'y versionne pas de données et on n'y lance pas de tests : ces outils restent sur le poste de développement. Les inclure alourdirait l'image (mlflow pèse à lui seul plusieurs centaines de Mo), rallongerait le build et augmenterait la surface d'attaque, sans aucun bénéfice en production.

## 3. Sprint 1 : le Dockerfile

Votre `Dockerfile` :

```dockerfile
# Image de MaintAI : le code et ses bibliothèques, sans les données ni le modèle.
# Construire : docker build -t maintai:0.4.0 .
FROM python:3.11-slim
WORKDIR /app
COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt
COPY maintai ./maintai
COPY ui ./ui
ENV MAINTAI_MODELS_DIR=/app/models \
    MAINTAI_DATA_PATH=/app/data/sensors.csv
EXPOSE 8000
CMD ["uvicorn", "maintai.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```


| Build                                          | Durée | Taille de l'image (`docker images`)        |
| ---------------------------------------------- | ------ | ------------------------------------------ |
| premier build (`--no-cache`)                   | 69,4 s | 1,13 GB sur le disque (260 MB compressés) |
| après une modification de`maintai/predict.py` | 3,3 s  | 1,13 GB sur le disque (260 MB compressés) |

Que signifie `CACHED` dans le journal du second build ?

`CACHED` indique que Docker a repris une couche déjà construite au lieu de réexécuter l'instruction. Lors du second build, `FROM`, `WORKDIR`, `COPY requirements-docker.txt` et `RUN pip install` sont marqués `CACHED`, car leurs fichiers d'entrée sont inchangés. Seuls `COPY maintai` (où `predict.py` a été modifié) et les instructions qui suivent sont rejoués, d'où 3 s au lieu de 69 s.

## 4. Sprint 1 : lancer un conteneur

Votre commande `docker run` (PowerShell) :

```
docker run -d --name maintai-api -p 8000:8000 --env-file .env -v "${PWD}\models:/app/models:ro" maintai:0.4.0
```


| Essai                           | Réponse                                                                                                   |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| `GET /health`                   | `200` `{"status":"ok","model_loaded":true}`                                                                |
| `POST /v1/predict` sans clé    | `401` `{"detail":"Clé API absente ou invalide"}`                                                          |
| `POST /v1/predict` avec la clé | `200` `{"failure_probability":0.9475,"alert":true,"threshold":0.3,"model_version":"2026-11-26T09:35:20Z"}` |

**Piège 1.** Sans l'option `-v ...models...`, que répondent `/health` et `/v1/predict` ? Pourquoi ?

`/health` renvoie `{"status":"ok","model_loaded":false}`, et `/v1/predict` (avec la clé) renvoie `503` : `{"detail":"Modèle non chargé : lancez python -m maintai.train puis redémarrez l'API"}`. Le modèle ne fait pas partie de l'image (`models/` est exclu par le `.dockerignore`), donc `/app/models` est vide dans le conteneur. Au démarrage, `Predictor.load` lève une `FileNotFoundError` ; l'API se lance malgré tout, mais sans modèle, et le signale. C'est le volume qui rend le modèle du PC visible dans le conteneur.

**Piège 2.** Avec `--host 127.0.0.1`, que disent `docker logs test` et `http://localhost:8002/health` ? Pourquoi ?

D'après `docker logs test`, l'API démarre sans problème :

```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

Pourtant, `curl http://localhost:8002/health` échoue avec `curl: (52) Empty reply from server`. Dans le conteneur, `127.0.0.1` désigne l'interface de bouclage **du conteneur lui-même**. Docker redirige le port 8002 du PC vers l'interface réseau du conteneur (`eth0`), sur laquelle uvicorn n'écoute pas : l'API n'accepte donc que les connexions internes au conteneur. Avec `0.0.0.0`, elle écoute sur toutes les interfaces et devient accessible depuis le PC.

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

Sortie de `docker compose ps` :

```
NAME        IMAGE           COMMAND                  SERVICE   CREATED          STATUS          PORTS
tp6-api-1   maintai:0.4.0   "uvicorn maintai.api…"   api       30 minutes ago   Up 30 minutes   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
tp6-ui-1    maintai:0.4.0   "python -m streamlit…"   ui        30 minutes ago   Up 30 minutes   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

Quelle URL affiche la barre latérale de l'interface ? D'où vient-elle ?

La barre latérale affiche `http://api:8000`. Cette adresse provient de la variable `MAINTAI_API_URL`, définie dans la section `environment` du service `ui` de `compose.yaml`. `ui/app.py` la lit avec `os.getenv("MAINTAI_API_URL", "http://localhost:8000")` : en dehors de Compose, la variable n'existe pas et c'est `localhost` qui s'applique par défaut.

Résultat des deux commandes `docker compose exec ui ...` (avec `api` puis avec `localhost`). Pourquoi la seconde échoue-t-elle ?

```
> docker compose exec ui python -c "import httpx;print(httpx.get('http://api:8000/health').text)"
{"status":"ok","model_loaded":true}

> docker compose exec ui python -c "import httpx;print(httpx.get('http://localhost:8000/health').text)"
httpx.ConnectError: [Errno 111] Connection refused
```

Compose relie les deux services par un réseau privé doté d'un DNS interne, qui traduit le nom de service `api` en adresse IP du conteneur de l'API. Depuis le conteneur `ui`, `localhost` renvoie au conteneur `ui` lui-même, où rien n'écoute sur le port 8000 : la connexion est refusée. Chaque conteneur dispose de son propre `localhost`.

Dernière ligne de `python -m pytest` à la fin du sprint 2 :

```
38 passed, 4 warnings in 19.68s
```

## 6. Décision : l'ADR 005

Dans `docs/adr/005-image-docker.md`. Résumez ici votre décision en deux phrases :

L'image `maintai:0.4.0` ne renferme que le code et les bibliothèques, en versions figées (`scikit-learn==1.8.0`, sans mlflow, dvc ni pytest), tandis que le modèle, les données et la clé API sont fournis au lancement par des volumes en lecture seule et par `env_file`. Une image unique sert à la fois l'API et l'interface : elle ne contient aucun secret, permet de déployer un nouveau modèle sans reconstruction, et garde le projet simple.

## 7. Questions de compréhension

1. Qu'est-ce qui entre dans l'image, et qu'est-ce qui arrive au lancement ? Donnez le moyen pour chaque élément.
   - **Intégré à l'image**, au moment du `docker build` :
     - le système et Python (`FROM python:3.11-slim`) ;
     - les bibliothèques (`COPY requirements-docker.txt` puis `RUN pip install`) ;
     - le code (`COPY maintai`, `COPY ui`) ;
     - les chemins par défaut (`ENV`) et la commande de démarrage (`CMD`).
   - **Fourni au lancement**, par `docker run` ou Compose :
     - le modèle, par un volume (`-v ./models:/app/models:ro`) ;
     - les données, par un volume (`./data:/app/data:ro`) ;
     - la clé API et les origines CORS, par `--env-file .env` ou `env_file` ;
     - l'URL de l'API pour l'interface, par `environment: MAINTAI_API_URL` ;
     - les ports, par `-p` ou `ports`.
2. Pourquoi la clé API n'est-elle jamais dans l'image ?
   Une image est faite pour circuler : on la pousse sur un registre, on la transmet à un collègue, on la déploie sur plusieurs serveurs. Tout son contenu peut être lu, avec `docker history`, `docker cp` ou en extrayant ses couches, et supprimer un fichier dans une couche suivante ne l'efface pas des couches précédentes. Une clé intégrée serait donc accessible à quiconque récupère l'image, et la changer obligerait à reconstruire. En la fournissant au lancement (`.env`, exclu à la fois par le `.dockerignore` et le `.gitignore`), chaque environnement a sa propre clé et une même image peut servir partout.
3. Livrer un modèle (TP4, TP5) : qu'est-ce que Docker ajoute à la liste ?
   Le TP4 apportait le code et des versions de bibliothèques figées (wheel, `requirements.txt`) ; le TP5 apportait la traçabilité du modèle et des données (MLflow, DVC). Docker ajoute **l'environnement d'exécution complet** : système, version de Python et bibliothèques exactes, réunis dans un seul artefact (`maintai:0.4.0`) qui s'exécute à l'identique sur toute machine équipée de Docker, sans `pip install` ni environnement virtuel. Il ajoute aussi la description du déploiement : ports, volumes, variables d'environnement, et l'assemblage de plusieurs services dans `compose.yaml`.

## 8. Le rendu Git

- Lien de la pull request : …
- Le tag `tp6` existe sur GitHub : oui / non
- `git status` avant le commit : `.env`, `models/` ou `data/*.csv` apparaissaient-ils ? oui / non

## 9. Ce qui reste flou

- La taille de l'image : 1,13 Go sur le disque pour une API de quelques centaines de lignes, en grande partie à cause de Streamlit, dont l'API n'a pas besoin. Vaut-il mieux deux images séparées, ou un build multi-étapes ?
- `depends_on` lance l'interface après le conteneur de l'API, mais n'attend pas que l'API réponde. Comment mettre en place correctement un `healthcheck` dans Compose ?
- Le conteneur s'exécute en `root` : quel est le risque concret, et comment passer à un utilisateur non privilégié (`USER`) sans casser l'accès aux volumes ?

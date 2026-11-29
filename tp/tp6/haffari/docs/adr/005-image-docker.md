# ADR 005 : Image Docker de MaintAI (modèle, données, clé et .dockerignore)

Date : 28/11/2026 · Auteurs : Aya Haffari

## Contexte
MaintAI doit tourner à l'identique sur n'importe quelle machine (celle d'un collègue, un serveur), sans réinstaller Python ni les bibliothèques. Mais le modèle, les données et la clé API évoluent à un rythme différent du code, et la clé est un secret : il faut décider ce qui entre dans l'image et ce qui arrive au lancement.

## Options étudiées
1. **Modèle dans l'image** (`COPY models/ ...`) : avantage, une seule unité à livrer, qui marche partout sans rien monter. Inconvénient : l'image grossit, il faut la reconstruire à chaque nouveau modèle, et elle mélange code et artefact entraîné (déjà versionné par DVC).
2. **Modèle monté par un volume** (`-v ./models:/app/models:ro`) : avantage, l'image reste petite et stable, on change de modèle sans rebuild, et le modèle reste géré par DVC. Inconvénient : le conteneur ne marche pas seul, il faut fournir le dossier (sinon l'API répond 503).
3. **Clé API dans l'image** (`ENV` ou `COPY .env`) : pratique, mais la clé reste lisible dans les couches de l'image (`docker history`) et part avec elle sur n'importe quel registre. Rejetée.
4. **Clé API par `--env-file .env`** : la clé n'existe qu'au lancement. Inconvénient : il faut gérer un fichier `.env` à part, hors Git.

## Décision
Le **code et ses bibliothèques** entrent dans l'image ; le **modèle** (volume en lecture seule), les **données** (volume) et la **clé API** (`--env-file` / `env_file`) arrivent **au lancement**. Raison principale : ces trois éléments changent plus souvent que le code, ou sont secrets, et ne doivent pas être figés ni diffusés avec l'image.

Le `.dockerignore` exclut :
- `data/`, `models/` : lourds, versionnés par DVC, montés par volume (les copier dans le contexte ralentirait le build et alourdirait l'image) ;
- `.env` : contient le secret, il ne doit jamais entrer dans une couche ;
- `mlflow.db`, `mlruns/`, `.dvc/` : suivi d'expériences et versionnage, inutiles pour servir l'API ;
- `.venv/`, `.git/`, `tests/`, caches (`__pycache__/`, `.pytest_cache/`, `.ruff_cache/`), `dist/`, `build/`, `*.egg-info/` : inutiles à l'exécution et très volumineux pour certains.

## Conséquences
Facilite : image petite, build rapide grâce au cache (bibliothèques avant le code), changement de modèle sans rebuild, aucun secret dans l'image. Rend plus difficile : lancer le conteneur demande un volume et un `.env` (d'où Compose, qui les décrit une fois dans `compose.yaml`). À surveiller : l'image épingle `scikit-learn==1.8.0`, la même version que l'entraînement, sinon le modèle ne se recharge pas ; et ne jamais enlever `.env` du `.dockerignore`.

# ADR 005 : ce qui entre dans l'image Docker de MaintAI

Date : 26/11/2026 ·  Auteurs : YASSER RAIS  Heure: 11:25

## Contexte

MaintAI doit fonctionner de la même façon sur toute machine où Docker est installé, qu'il s'agisse de l'API (port 8000) ou de l'interface Streamlit (port 8501). Le modèle a été produit avec scikit-learn 1.8.0 et doit être relu avec cette même version. Par ailleurs, la clé API ne doit jamais être diffusée. Il faut donc trancher : qu'est-ce qui est intégré à l'image, et qu'est-ce qui est fourni au lancement ?

## Options étudiées

1. **Tout mettre dans l'image** : code, bibliothèques, modèle, données et `.env`.
   - Avantage : un seul `docker run` suffit, sans aucun fichier à préparer sur le PC.
   - Inconvénients : n'importe qui ayant l'image peut lire la clé (`docker history`, `docker cp`) ; chaque réentraînement oblige à reconstruire l'image ; et celle-ci grossit avec les données.
2. **Mettre le code et les bibliothèques dans l'image, et fournir le reste au lancement** : le modèle et les données arrivent par des volumes en lecture seule, la clé par `--env-file` ou `env_file`.
   - Avantages : aucun secret dans l'image ; un nouveau modèle se déploie par un simple redémarrage, sans reconstruction ; la même image sert en test et en production.
   - Inconvénients : `models/` et `.env` doivent être présents sur la machine. Si l'on oublie le volume, l'API démarre sans modèle (`model_loaded: false`, puis 503).
3. **Faire une image par service** (l'API d'un côté, l'interface de l'autre) plutôt qu'une image commune.
   - Avantages : des images plus légères, et l'API n'embarque pas Streamlit.
   - Inconvénients : deux Dockerfiles et deux listes de dépendances à maintenir et à garder cohérentes.

## Décision

L'option 2 est retenue, avec **une seule image `maintai:0.4.0`** pour les deux services. Elle part de `python:3.11-slim` et installe `requirements-docker.txt`, dont les versions sont figées (`scikit-learn==1.8.0`) ; elle n'inclut ni mlflow, ni dvc, ni pytest. Ce choix repose sur deux exigences : la clé API ne doit jamais se trouver dans un artefact partageable, et le modèle doit pouvoir être remplacé sans reconstruire l'image. Tant que le projet reste petit, une image unique est la solution la plus simple.

## Conséquences

- L'image contient le code (`maintai/`, `ui/`) et les bibliothèques. Le reste est fourni au lancement : le modèle (`./models:/app/models:ro`), les données (`./data:/app/data:ro`) et la clé (`env_file: .env`). C'est le `.dockerignore` qui garantit cette séparation.
- Le cache de build joue pleinement : les bibliothèques étant installées avant la copie du code, une modification du code se reconstruit en 3 s environ, contre 70 s pour un build complet.
- L'API doit écouter sur `0.0.0.0` : avec `127.0.0.1`, elle ne serait pas joignable depuis le PC.
- Dans Compose, l'interface s'adresse à `http://api:8000`, c'est-à-dire au nom du service, et non à `localhost`.
- Points de vigilance :
  - l'image occupe 1,13 Go sur le disque, dont une bonne partie pour Streamlit, inutile à l'API ; si cette taille devient un problème, il faudra passer à l'option 3 ;
  - le conteneur s'exécute en `root` ;
  - `depends_on` n'attend pas que l'API soit réellement prête ; un `healthcheck` sur `/health` réglerait ce point.

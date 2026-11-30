# ADR 005 : Contenu de l'image Docker de MaintAI

Date : 29/11/2026 · Auteurs : Sabrine Loksairi

## Contexte
MaintAI doit tourner sur un serveur où personne ne prépare de `.venv`. Nous l'emballons dans une image Docker, `maintai:0.4.0`, partagée par l'API et l'interface Streamlit. Il faut décider ce qui entre dans cette image, et ce qui arrive seulement au lancement du conteneur.

## Décision 1 : le modèle, dans l'image ou par un volume ?

### Options étudiées
1. **Le modèle dans l'image** (`COPY models ./models`) : l'image est autonome, une seule commande suffit pour tout lancer, et le code et le modèle sont livrés ensemble, toujours compatibles.
2. **Le modèle par un volume** (`-v ./models:/app/models:ro`) : l'image ne contient que le code et les bibliothèques ; le modèle est lu sur le PC ou le serveur au lancement.

### Décision
Nous retenons le **volume, en lecture seule**. Un nouveau modèle (séance 7 : nouveau run MLflow, nouvelles données DVC) se déploie en remplaçant le dossier `models/` et en redémarrant le conteneur, sans reconstruire l'image. La même image sert pour tous les modèles, et le conteneur ne peut pas modifier le modèle (`:ro`).

### Ce que l'autre option ferait gagner et perdre
- **Gagné avec le modèle dans l'image :** une image autonome, sans risque d'oublier le volume, et une version de code toujours associée à la même version de modèle.
- **Perdu :** il faudrait reconstruire et redistribuer toute l'image à chaque ré-entraînement, l'image grossirait, et le modèle, qui est une donnée de l'entreprise, partirait avec chaque copie de l'image.

### Conséquences
- Oublier le volume donne `"model_loaded": false` sur `/health` et un **503** sur `/v1/predict` : l'API démarre, mais ne peut pas prédire.
- Il faut entraîner le modèle (`python -m maintai.train`) avant de lancer le conteneur, sur la machine qui l'héberge.
- Le modèle doit avoir été écrit avec `scikit-learn==1.8.0`, la version figée dans `requirements-docker.txt`.

## Décision 2 : ce que `.dockerignore` laisse dehors

| Laissé dehors | Pourquoi |
|---|---|
| `data/`, `models/` | Ils arrivent par des volumes au lancement (décision 1) et changent sans nouveau code. |
| `.env` | C'est le secret : il arrive avec `--env-file .env` ou `env_file:`. Une image se partage et se publie : un secret copié dedans serait lisible par toute personne qui a l'image. |
| `mlflow.db`, `mlruns/`, `.dvc/` | Le suivi des entraînements et le cache des données servent au développement, pas au service. Ils sont lourds et grossissent. |
| `.venv/`, `__pycache__/`, `dist/`, `build/`, `*.egg-info/` | Ils sont propres au PC (Windows) : l'image installe ses propres bibliothèques Linux avec `pip`. |
| `.git/`, `tests/` | L'historique et les tests ne servent pas à faire tourner l'API. |

### Ce que l'autre option ferait gagner et perdre
- **Gagné en n'ignorant rien :** un `Dockerfile` plus simple, avec `COPY . .`.
- **Perdu :** la clé API dans l'image, une image bien plus lourde, un contexte de build plus long à envoyer, et le cache des couches cassé à chaque modification d'un fichier inutile.

## Décision 3 : l'ordre des couches et les versions figées
- Les bibliothèques (`COPY requirements-docker.txt`, puis `RUN pip install`) sont installées **avant** le code : après une modification du code, Docker réutilise la couche d'installation (`CACHED`) et le build passe de plusieurs minutes à quelques secondes.
- Toutes les versions sont figées (`==`), en particulier `scikit-learn==1.8.0`, la version qui a écrit le modèle : on évite l'`InconsistentVersionWarning` du TP4.
- `mlflow`, `dvc`, `pytest` et `build` ne sont pas dans l'image : on n'y entraîne pas et on n'y teste pas. L'image reste plus légère et expose moins de code.
- **Gagné avec une seule installation large (`requirements.txt` complet) :** un seul fichier de dépendances à maintenir. **Perdu :** une image plus lourde et plus lente à construire.

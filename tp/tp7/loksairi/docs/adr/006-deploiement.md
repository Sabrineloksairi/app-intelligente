# ADR 006 : déployer MaintAI par une image publiée sur ghcr.io et un modèle livré à part

Date : 03/12/2026 · Auteur : Sabrine Loksairi

## Contexte
Le chef de projet veut que la version en service soit une version testée, qu'on puisse remplacer par la précédente en une minute. La machine de déploiement n'a ni Python ni le code source : elle ne doit pas construire l'application, seulement la faire tourner.

## Options étudiées
1. **Construire sur la machine de déploiement** (`git clone`, puis `docker compose up --build`) : simple, rien à publier. Mais il faut Git et le code sur la machine, chaque construction peut donner un résultat différent (bibliothèques téléchargées ce jour-là), rien ne garantit que ce code a passé les tests, et revenir en arrière demande de reconstruire.
2. **Copier l'image à la main** (`docker save` sur un PC, `docker load` sur l'autre) : pas de registre. Mais la copie est manuelle et lourde (environ 1 Go), sans lien clair avec un run de CI ni avec un numéro de version.
3. **Image publiée par la CI sur ghcr.io pour chaque tag `v*`, modèle livré par l'artefact du même run** (retenue) : la machine télécharge une image déjà testée, nommée par sa version (`maintai:v0.5.0`), et la version qui tourne est une ligne du `.env`.
4. **Mettre le modèle dans l'image** : une seule chose à livrer. Mais il faudrait reconstruire et republier l'image à chaque réentraînement, et l'image deviendrait plus lourde ; on a choisi au TP6 (ADR 005) de garder le modèle hors de l'image.

## Décision
L'option 3. Le job `image` de la CI ne démarre que si le job `test` est vert (`needs: test`), et il ne publie que pour un tag `v*` (`if: startsWith(github.ref, 'refs/tags/v')`), avec le jeton temporaire `GITHUB_TOKEN`. Sur la machine de déploiement, le dossier contient seulement `compose.yaml` (sans `build`), un `.env` écrit à la main (`MAINTAI_IMAGE=ghcr.io/sabrineloksairi/maintai:v0.5.0` et la clé API) et les dossiers `models/` et `data/` de l'artefact `maintai-modele` du run du tag, montés en lecture seule ; `logs/` est écrit par l'API. `docker compose up -d` télécharge l'image.

**Revenir en arrière** : remettre l'ancien tag dans `MAINTAI_IMAGE`, puis `docker compose up -d`. Mesuré : passage à `v0.5.1` en 39 s (dont 33 s de téléchargement), retour à `v0.5.0` en 5 s, car l'image précédente est encore sur la machine.

## Conséquences
- **Facilite** : la version en service est exactement l'image testée par la CI et nommée par un tag ; changer de version ou revenir en arrière tient en une ligne et quelques secondes ; la machine n'a besoin que de Docker ; aucun mot de passe n'est écrit dans le dépôt.
- **Coûte** :
  - l'image est publique sur ghcr.io (n'importe qui peut la télécharger ; acceptable car elle ne contient ni modèle, ni données, ni clé) ;
  - le modèle est copié à la main depuis l'artefact, qui expire après un certain temps : il faut garder une copie, et vérifier que le modèle correspond bien à la version de l'image ;
  - le retour arrière de l'image ne fait pas revenir le modèle : si le modèle change, il faut aussi garder l'ancien dossier `models/` ;
  - une seule machine, sans redondance : si elle s'arrête, le service s'arrête (`restart: unless-stopped` ne couvre que les redémarrages) ;
  - le `.env` et la clé sont gérés à la main sur chaque machine.
- **À surveiller** : `/health` (`model_loaded` doit être `true`), `/stats` (erreurs 5xx), et `python -m maintai.drift` dans le conteneur ; un journal de prédictions qui grossit sans fin dilue les dérives récentes.

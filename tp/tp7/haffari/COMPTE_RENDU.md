# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** G1 5IA  ·  **Membre :** Aya Haffari (dépôt personnel `eyahaf2/maintai-tp7`)  ·  **Date :** 03/12/2026

---

## 1. Mise en place (dans `TP/TP7`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml` (à la racine du dépôt, et non dans `TP/TP7`). Le projet est dans `TP/TP7`, et le workflow y travaille grâce à `defaults.run.working-directory: TP/TP7`.

Dernière ligne de `python -m pytest` après la mise en place :

```
8 failed, 42 passed, 6 warnings in 80.12s (0:01:20)
```

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
# Intégration continue de MaintAI (TP7).
# GitHub ne lit ce fichier qu'à la racine du dépôt : .github/workflows/ci.yml
# À chaque push sur main et à chaque pull request : lint, entraînement, tests, image Docker.
# À chaque tag v* (v0.5.0, v0.5.1...) : l'image est en plus publiée sur ghcr.io.

name: ci

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:

defaults:
  run:
    working-directory: TP/TP7          # le projet est dans ce dossier du dépôt

jobs:
  test:
    runs-on: ubuntu-latest             # une machine Linux neuve, prêtée par GitHub
    steps:
      - uses: actions/checkout@v5      # 1. récupérer le code du commit
      - uses: actions/setup-python@v6  # 2. installer Python, comme sur nos PC
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: TP/TP7/requirements.txt
      - run: pip install -r requirements.txt   # 3. les bibliothèques (versions figées)...
      - run: pip install -e .                  #    ...puis le package maintai
      - run: ruff check maintai tests ui       # 4. le style du code
      - run: python -m maintai.dataset         # 5. produire les données...
      - run: python -m maintai.train           #    ...et le modèle
      - run: python -m pytest                  # 6. les tests
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            TP/TP7/models/
            TP/TP7/data/sensors.csv

  image:
    needs: test                        # ne démarre que si le job test est vert
    runs-on: ubuntu-latest
    permissions:
      contents: read                   # lire le code du dépôt
      packages: write                  # écrire l'image dans ghcr.io
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')   # seulement pour un tag v* (v0.5.0...)
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Le premier run de la pull request (#1, avec le `ci.yml` du starter) :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/eyahaf2/maintai-tp7/pull/1/checks (run `ci #1`) |
| durée | 1 min 4 s |
| étape en échec | job `image`, étape « Publier l'image (tags v* seulement) » (le job `test` est vert : il ne fait que récupérer le code, installer Python et préparer l'artefact) |
| étapes et job « skipped » | aucun : sans `needs` ni condition `if`, le job `image` a tourné et tenté de publier |
| tests en échec (journal de l'étape rouge) | pas de test lancé à ce stade. Journal : `Login Succeeded`, puis `error parsing reference: "ghcr.io/eyahaf2/maintai:1/merge" is not a valid repository/tag: invalid reference format`, `Process completed with exit code 1` |

Captures : `captures/01_run1_rouge_starter.png`, `captures/02_run1_jobs_test_vert_image_rouge.png`, `captures/03_run1_journal_publier_image.png`.

![run 1 rouge](captures/01_run1_rouge_starter.png)

![jobs du run 1](captures/02_run1_jobs_test_vert_image_rouge.png)

![journal de l'étape rouge](captures/03_run1_journal_publier_image.png)

Après le sprint 1 (`ci.yml` complété), le run `ci #2` (1 min 28 s) est resté rouge : d'après le test local, ce sont les 5 tests de `tests/test_monitoring.py` qui échouaient, ils ne sont corrigés qu'au sprint 2. Le run `ci #4`, après le sprint 2, est vert (2 min 41 s).

![runs rouges puis vert](captures/04_runs_rouge_puis_vert.png)

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

Je n'ai pas fait l'essai. D'après le polycopié, l'onglet Actions reste vide : GitHub ne lit les workflows que dans `.github/workflows/` à la **racine** du dépôt, un fichier rangé dans un sous-dossier est ignoré (et le test `test_ci.py` le signale aussi : « déplacez le dossier .github à la racine du dépôt »).

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Un run rouge signifie qu'au moins une vérification échoue (installation, style, tests ou construction de l'image). Fusionner mettrait dans `main` un code qui ne passe pas ses propres contrôles, et `main` doit toujours rester dans un état qui marche : c'est de lui que partent les tags et les images déployées.

## 3. Sprint 2 : surveiller

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-03 13:19:55,668 INFO POST /v1/predict 200 15.3 ms
api-1  | 2026-12-03 13:19:55,687 INFO POST /v1/predict 200 13.8 ms
api-1  | 2026-12-03 14:09:12,867 INFO POST /v1/predict 200 57.5 ms
```

Réponse de `GET /stats` après vos essais :

```
{"requests":101,"errors":0,"mean_latency_ms":59.8,"by_status":{"200":101}}
```

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` | 50 relevés reçus : `temperature_c` 0.02 ok, `vibration_mm_s` 0.06 ok, `load_pct` 0.02 ok, `runtime_hours` 0.12 ok. « Pas de dérive. » | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` | 100 relevés reçus : `temperature_c` **0.76 DÉRIVE**, `vibration_mm_s` 0.03 ok, `load_pct` 0.04 ok, `runtime_hours` 0.13 ok | 1 |

Le run de la pull request après le sprint 2 : `ci #4`, 2 min 41 s, vert (jobs `test` et `image`).

![PR : tous les contrôles passent](captures/05_pr_all_checks_passed.png)

![PR fusionnée](captures/06_pr_fusionnee.png)

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
ghcr.io/eyahaf2/maintai:v0.5.0
```

Au premier essai, le run du tag `v0.5.0` (`ci #6`) a échoué à la publication avec `error from registry: denied` (toutes les couches avaient été envoyées, mais le registre a refusé de finaliser l'image). Après vérification des réglages (paquet ghcr.io et droits des workflows du dépôt), je l'ai relancé avec « Re-run failed jobs » et la seconde tentative a réussi.

![run du tag, refus du registre](captures/07_tag_v050_denied.png)

![run du tag v0.5.0, vert après relance](captures/08_tag_v050_vert.png)

Sur le PC de déploiement (prénom du membre : Aya, son propre PC), sortie de `docker compose ps` :

```
NAME                 IMAGE                            COMMAND                  SERVICE   CREATED          STATUS          PORTS
maintai-prod-api-1   ghcr.io/eyahaf2/maintai:v0.5.0   "uvicorn maintai.api…"   api       18 seconds ago   Up 12 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
maintai-prod-ui-1    ghcr.io/eyahaf2/maintai:v0.5.0   "python -m streamlit…"   ui        16 seconds ago   Up 11 seconds   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.1.36:8000/health` | 200, `{"status":"ok","model_loaded":true}` : testé depuis le PC de déploiement lui-même, par l'adresse du réseau (pas depuis un autre appareil, voir la remarque ci-dessous) |
| l'interface Streamlit | `http://192.168.1.36:8501` | non testée depuis un autre appareil |
| `simulate --url ... --hotter 15` | `http://192.168.1.36:8000` | 50 relevés envoyés : 19 alertes (puis la dérive est détectée dans le conteneur) |

**Remarque honnête.** Je n'ai pas pu faire ces essais depuis un second appareil : mon téléphone n'avait pas de connexion utilisable, et le réseau a changé en cours de séance (mon PC est passé de `192.168.28.100` à `192.168.1.36`). Le pare-feu Windows a été ouvert pour les ports 8000 et 8501. L'API a bien répondu par l'adresse du réseau, mais ce test mériterait d'être refait avec un autre PC du même Wi-Fi.

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.54   DÉRIVE
  vibration_mm_s   écart  0.01   ok
  load_pct         écart  0.06   ok
  runtime_hours    écart  0.14   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
```
(code de sortie 1, journal vidé avant l'envoi de 50 relevés chauds seuls)

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Au sprint 2, le journal contenait 50 relevés normaux **puis** 50 relevés chauds : la moyenne des 100 relevés est tirée vers la référence par les relevés normaux, donc l'écart n'est que de **0,76** écart-type. Sur le PC de déploiement, après avoir vidé le journal, je n'ai envoyé que des relevés chauds (+15 °C) : leur moyenne est entièrement décalée, et l'écart monte à **1,54**. Au sprint 2, la dérive existe mais elle est « diluée » dans des relevés normaux ; c'est aussi pourquoi `drift` a besoin d'assez de relevés récents pour être fiable.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/eyahaf2/maintai:v0.5.0` | 0.5.0 | 1,6 s (déjà en service) |
| version 2 | `ghcr.io/eyahaf2/maintai:v0.5.1` | 0.5.1 | 289,7 s (avec le téléchargement de l'image) |
| retour arrière | `ghcr.io/eyahaf2/maintai:v0.5.0` | 0.5.0 | 19,2 s (l'image est déjà sur le PC) |

La version 0.5.1 vient d'une pull request qui change `__version__` dans `maintai/__init__.py` (run vert, puis fusion et tag `v0.5.1`, run du tag vert).

![PR 0.5.1 verte](captures/09_pr_version_051_verte.png)

![run du tag v0.5.1 vert](captures/10_tag_v051_vert.png)

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut : Docker Desktop, le fichier `compose.yaml` de `deploy/`, un `.env` écrit à la main (la ligne `MAINTAI_IMAGE`, la clé API), les dossiers `models/` et `data/` (l'artefact `maintai-modele` du run) à côté de `compose.yaml`, et un accès à ghcr.io pour télécharger l'image. Il n'y a **pas** : Python, le code source, Git, l'environnement virtuel, MLflow ni DVC, ni la clé API dans l'image.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Sur un PC (Docker Desktop) et sur les machines Linux prêtées par GitHub Actions | Sur un cluster Kubernetes (Kind, Minikube, EKS, AKS, GKE...) | Dans le cloud Microsoft Azure (service géré) |
| Ce qu'il faut installer ou payer | Python, Docker, Git : gratuit pour nous (dépôt GitHub, ghcr.io) | Un cluster Kubernetes à installer et administrer ; ressources lourdes (de l'ordre de 8 coeurs, 16 Go de RAM et 100 Go de disque pour une simple évaluation) | Un abonnement Azure ; le service lui-même n'est pas facturé en plus, on paie le calcul (machines, endpoints) et le stockage consommés |
| Suivi des expériences | MLflow (`mlflow.db`, `mlruns/`) et DVC pour les données et le modèle | Pipelines garde l'historique des exécutions ; Katib pour les essais d'hyperparamètres | Suivi intégré dans le workspace, compatible MLflow |
| Pipeline d'entraînement planifié | `ci.yml` entraîne à chaque push et pull request ; un déclenchement planifié (`schedule`) est possible mais non fait ici | Kubeflow Pipelines : workflows ML portables, étapes en conteneurs | Pipelines gérés, intégrés à Azure DevOps et GitHub Actions |
| Mise en service du modèle | Image Docker publiée sur ghcr.io par un tag `v*`, lancée avec `docker compose` ; retour arrière en changeant `MAINTAI_IMAGE` | KServe (modèles servis comme API sur Kubernetes) | Managed online endpoints : déploiement, mise à l'échelle et sécurité gérés par Azure |
| Surveillance | `/stats`, journal des requêtes et `maintai.drift` (code écrit par nous) | À assembler (par exemple avec Prometheus) | Surveillance intégrée : exactitude, dérive des données |
| Quand ça vaut la complexité | Une petite équipe, un seul modèle, un seul serveur : c'est le cas de MaintAI | Plusieurs équipes et beaucoup de modèles, avec une équipe qui sait déjà exploiter Kubernetes | Une entreprise déjà sur Azure qui veut déléguer l'infrastructure et la gouvernance |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Je recommande de garder notre chaîne actuelle : un seul modèle, une petite équipe et un seul serveur de déploiement, donc aucun besoin d'un cluster Kubernetes (Kubeflow) ni d'un abonnement cloud (Azure ML). Notre chaîne est gratuite, déjà testée par la CI, et le retour arrière se fait en changeant une ligne du `.env` (environ 19 s mesurées). Je changerais d'avis si le nombre de modèles et de machines surveillées augmentait beaucoup (il faudrait une mise à l'échelle automatique et une surveillance centralisée), ou si l'entreprise cliente imposait Azure ; Kubeflow n'aurait de sens qu'avec une équipe qui exploite déjà Kubernetes.

Sources : kubeflow.org (composants Pipelines, Katib, KServe), documentation SUSE AI Factory (ressources minimales pour évaluer Kubeflow), documentation Microsoft (tarification Azure ML, managed online endpoints), page Azure MLOps (surveillance de la dérive, interopérabilité avec GitHub Actions).

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

L'image est publiée sur ghcr.io par un tag `v*` (seulement après des tests verts) et téléchargée par `docker compose up` sur le PC de déploiement, où la version en service est une ligne du `.env` ; le modèle et les données viennent de l'artefact du même run, posés à côté de `compose.yaml`. Le retour arrière consiste à remettre l'ancien tag dans `MAINTAI_IMAGE` et à relancer `docker compose up -d` (environ 19 s mesurées).

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine neuve, que le code s'installe, respecte le style (`ruff`), que les données et le modèle se produisent, que les 50 tests passent et que l'image Docker se construit. Elle ne vérifie pas que le modèle est bon sur des données réelles, ni que l'application fonctionne sur le serveur de déploiement, ni que les relevés futurs ressembleront à ceux de l'entraînement : c'est le rôle de la surveillance.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Chaque push, même en cours de travail, produirait une image dont personne ne sait si elle est stable. Le premier run l'a montré : sans condition, l'étape de publication tournait aussi sur une pull request et échouait (`ghcr.io/eyahaf2/maintai:1/merge` n'est pas un nom d'image valide). Un tag `v*` est un choix volontaire d'une version testée et nommée (v0.5.0, v0.5.1), que l'on peut redéployer ou retrouver pour revenir en arrière.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   Du jeton `secrets.GITHUB_TOKEN`, que GitHub crée automatiquement pour chaque run et injecte dans le workflow. Il n'est jamais écrit dans le fichier ni dans Git, il expire à la fin du run, et les droits qu'il donne sont limités par le bloc `permissions` (lire le contenu, écrire les paquets).
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Le troisième niveau : le modèle reçoit-il encore des données qui ressemblent à celles de l'entraînement ? `/health` ne dit que « le service répond » (niveau 1), et le journal des requêtes ne dit que « les requêtes se passent bien » (niveau 2). La dérive (`maintai.drift`) compare les relevés reçus à la référence d'entraînement : elle a détecté les relevés chauds avec un écart de 1,54 sur `temperature_c`.

## 8. Le rendu Git

- Lien de la pull request : https://github.com/eyahaf2/maintai-tp7/pull/3 (rendu : compte rendu, ADR 006, captures). Sprints 1 et 2 : https://github.com/eyahaf2/maintai-tp7/pull/1 ; version 0.5.1 : https://github.com/eyahaf2/maintai-tp7/pull/2
- La CI est verte sur la pull request : oui (`ci / test` et `ci / image` réussis sur la pull request de rendu)
- Le tag `tp7` existe sur GitHub : oui (avec les tags `v0.5.0` et `v0.5.1` de la publication des images)
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (dossier de dépôt préparé sans ces fichiers, et `.gitignore` les exclut)
- Relecture : je travaille dans mon propre dépôt, sans second relecteur pour le moment ; la relecture par un camarade reste à faire si le professeur l'exige.

## 9. Ce qui reste flou

Je n'ai pas pu tester l'accès depuis un second appareil, et je ne maîtrise pas encore les problèmes de réseau (adresse qui change, isolation des appareils, pare-feu). Je dois aussi mieux comprendre pourquoi la publication sur ghcr.io a d'abord été refusée (`denied`) avant de réussir à la relance : les droits du paquet et ceux du workflow se règlent à deux endroits différents. Enfin, je veux m'entraîner à choisir le bon seuil de dérive : 0,5 écart-type me paraît arbitraire.

# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais  ·  **Membre :** Sabrine Loksairi
**Date :** jeudi 03/12/2026  ·  **Heure :** séance de 09h30 à 12h20 (rendu à 12h20)

> Organisation : chaque membre travaille seul. Mon projet est dans `tp/tp7/loksairi` (code, tests, `Dockerfile`, `deploy/`, ce compte rendu et mes captures). Au début, je l'avais mis directement dans `tp/tp7` ; je l'ai déplacé dans mon dossier, et `ci.yml` pointe maintenant sur `tp/tp7/loksairi`. Le dépôt utilise des minuscules : c'est ce chemin exact qui est écrit dans `ci.yml`.

---

## 1. Mise en place (dans `tp/tp7/loksairi`)

Où se trouve votre fichier `ci.yml` dans le dépôt (chemin complet depuis la racine) ?

`.github/workflows/ci.yml`, à la racine du dépôt `app-intelligente` (et non dans le dossier du projet). Le projet, lui, est dans `tp/tp7/loksairi`.

Dernière ligne de `python -m pytest` après la mise en place :

```
========== 9 failed, 41 passed, 4 warnings in 34.24s ==========
```

Le polycopié annonce 8 échecs. Le 9e vient de `test_workflow_works_in_the_project_folder` : le `ci.yml` du starter indique `TP/TP7` alors que le dossier du projet était `tp/tp7` (`assert 'TP/TP7' == 'tp/tp7'`). Il est corrigé au sprint 1 : `working-directory` doit être exactement le chemin du projet depuis la racine, minuscules comprises.

## 2. Sprint 1 : le fichier ci.yml

Votre fichier `ci.yml` (les deux jobs) :

```yaml
defaults:
  run:
    working-directory: tp/tp7/loksairi   # mon projet est dans ce dossier du dépôt

jobs:
  test:
    runs-on: ubuntu-latest             # une machine Linux neuve, prêtée par GitHub
    steps:
      - uses: actions/checkout@v5      # 1. récupérer le code du commit
      - uses: actions/setup-python@v6  # 2. installer Python, comme sur nos PC
        with:
          python-version: "3.11"
          cache: pip
          cache-dependency-path: tp/tp7/loksairi/requirements.txt
      - run: pip install -r requirements.txt   # 3. les bibliothèques (versions figées)...
      - run: pip install -e .                  #    ... puis le package maintai, en mode éditable
      - run: ruff check maintai tests ui       # 4. le style
      - run: python -m maintai.dataset         # 5. les données...
      - run: python -m maintai.train           #    ... puis le modèle
      - run: python -m pytest                  # 6. les tests
      - uses: actions/upload-artifact@v6       # 7. le modèle produit, téléchargeable depuis la page du run
        with:
          name: maintai-modele
          path: |
            tp/tp7/loksairi/models/
            tp/tp7/loksairi/data/sensors.csv

  image:
    needs: test                        # ne démarre que si le job test est vert
    runs-on: ubuntu-latest
    permissions:
      contents: read                   # lire le code du dépôt
      packages: write                  # publier l'image sur ghcr.io
    steps:
      - uses: actions/checkout@v5
      - run: docker build -t maintai:ci .
      - name: Publier l'image (tags v* seulement)
        if: startsWith(github.ref, 'refs/tags/v')   # seulement pour un tag v* (v0.5.0, v0.5.1...)
        run: |
          IMAGE=ghcr.io/${GITHUB_REPOSITORY_OWNER,,}/maintai:${GITHUB_REF_NAME}
          echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u "${{ github.actor }}" --password-stdin
          docker tag maintai:ci "$IMAGE"
          docker push "$IMAGE"
          echo "Image publiée : $IMAGE"
```

Après le sprint 1, sur mon PC : `5 failed, 45 passed` (les 4 tests de `test_ci.py` passent, il reste les 5 de `test_monitoring.py`).

Le premier run de la pull request :

| Question | Réponse |
|---|---|
| lien du run (onglet Actions) | https://github.com/Sabrineloksairi/app-intelligente/actions/runs/47086953631 (pull request #7, commit `a9e3d48`) |
| durée | job `test` en échec au bout de 1 min 28 s (étape `pytest` : 18 s) |
| étape en échec | `Run python -m pytest` : « Process completed with exit code 1 » |
| étapes et job « skipped » | l'étape `actions/upload-artifact@v6` (et le « Post Run » de setup-python) ; le job `image` entier (« ci / image : Skipped »), car il a `needs: test` |
| tests en échec (journal de l'étape rouge) | `5 failed, 45 passed` : `test_each_request_is_logged_with_its_status_and_duration` (StopIteration), `test_stats_count_requests_and_server_errors` (`assert 0 == (0 + 3)`), `test_each_prediction_is_written_to_the_log` (FileNotFoundError sur `logs/predictions.jsonl`), `test_hotter_machines_drift_on_temperature_only` (`assert False`), `test_drift_command_exit_code` (`assert 0 == 1`) |

Captures : `captures/01_run_rouge_pytest.png` (journal de l'étape rouge) et `captures/02_pr_run_rouge.png` (la pull request avec « 1 failing, 1 skipped »).

**Piège.** Avec `ci.yml` resté dans `TP/TP7/.github/workflows/`, que montre l'onglet Actions ? Pourquoi ?

L'onglet Actions reste vide : aucun run ne démarre, ni au push ni à l'ouverture de la pull request. GitHub ne lit les workflows que dans `.github/workflows/` à la racine du dépôt ; un dossier `.github` placé dans un sous-dossier est pour lui un dossier ordinaire. C'est pour cela qu'on a déplacé `.github` à la racine (et `test_ci.py` le vérifie : il cherche `ci.yml` à côté du dossier `.git`).

Pourquoi ne faut-il pas fusionner une pull request rouge ?

Parce que `main` doit toujours contenir du code qui passe les tests : c'est la première garantie demandée par le chef de projet. Fusionner une pull request rouge mettrait du code cassé dans `main` pour tout le groupe, et un tag posé ensuite publierait une image non testée. De plus, avec un run rouge, le job `image` n'a même pas été exécuté : on ne sait pas si l'image se construit.

## 3. Sprint 2 : surveiller

Ce que j'ai écrit :
- `maintai/api/main.py`, middleware `log_requests` : `start = time.perf_counter()` avant `await call_next(request)`, durée `(time.perf_counter() - start) * 1000` en millisecondes, `stats.record(code, ms)`, puis `logger.info("%s %s %d %.1f ms", méthode, chemin, code, ms)` ;
- `maintai/api/main.py`, route `predict` : `log_prediction(get_settings().predictions_log, reading.model_dump(), result)` après la prédiction ;
- `maintai/drift.py`, `mean_shift` : `abs(current.mean() - reference.mean()) / reference.std()`.

Résultat sur mon PC : `50 passed, 4 warnings in 22.35s` (capture `captures/03_pytest_50_passed.png`).

Trois lignes de `docker compose logs api` :

```
api-1  | 2026-12-03 10:51:18,782 INFO POST /v1/predict 200 53.4 ms
api-1  | 2026-12-03 10:52:07,275 INFO POST /v1/predict 200 9.4 ms
api-1  | 2026-12-03 10:52:28,136 INFO GET /stats 200 1.6 ms
```

Chaque requête produit aussi la ligne d'Uvicorn (`INFO: 172.21.0.1:51420 - "POST /v1/predict HTTP/1.1" 200 OK`) ; la nôtre ajoute la durée.

Réponse de `GET /stats` après vos essais :

```
{"requests":100,"errors":0,"mean_latency_ms":51.8,"by_status":{"200":100}}
```

(100 prédictions, aucune erreur 5xx. Un second appel quelques minutes plus tard donne `"requests":101` : l'appel à `/stats` précédent est compté à son tour. Capture `captures/06_stats_logs.png`.)

| Relevés envoyés | Commande | Sortie de `python -m maintai.drift` (variable, écart) | Code de sortie |
|---|---|---|---|
| normaux | `simulate --key ...` (50 relevés, 10 alertes) | 50 relevés reçus ; `temperature_c` 0.02, `vibration_mm_s` 0.06, `load_pct` 0.02, `runtime_hours` 0.12 : « Pas de dérive. » | 0 |
| puis plus chauds | `simulate --key ... --hotter 15 --seed 2` (50 relevés, 19 alertes) | 100 relevés reçus ; `temperature_c` **0.76 DÉRIVE**, `vibration_mm_s` 0.03, `load_pct` 0.04, `runtime_hours` 0.13 : « Dérive sur : temperature_c » | 1 |

(capture `captures/05_drift_derive.png` ; dans PowerShell, `echo $LASTEXITCODE` remplace `echo %errorlevel%`.)

L'écart n'est que de 0,76 et non 1,5 (15 °C = 1,5 écart-type) : le journal contient les 50 relevés normaux **et** les 50 relevés chauds, donc la moyenne des relevés reçus n'est décalée que de 7,5 °C environ. La limite étant 0,5, la dérive est quand même détectée, et seulement sur `temperature_c`.

Le run de la pull request après le sprint 2 : lien, durée, résultat.

Pull request #7, commit `9fc2f24` : « All checks have passed », `ci / test` réussi en 1 min (50 passed sur la machine Linux de GitHub) et `ci / image` réussi en 1 min (l'image est construite, mais pas publiée, faute de tag). Lien : https://github.com/Sabrineloksairi/app-intelligente/pull/7/checks — capture `captures/04_pr_run_vert.png`.

## 4. Sprint 3 : publier et déployer

Le nom complet de l'image publiée (dernière ligne de l'étape « Publier l'image ») :

```
Image publiée : ghcr.io/sabrineloksairi/maintai:v0.5.0
```

Run du tag `v0.5.0` : run #4 (« Merge pull request #7 »), job `image` réussi en 1 min 8 s, étape « Publier l'image » exécutée (9 s), digest `sha256:2c1e2b03…`. Pour le push sur `main` (run #3), la même étape était « skipped » : seul un tag `v*` publie. Le paquet `maintai` a ensuite été passé en **Public** (« Package settings », « Change visibility »). Captures `07_image_publiee.png`.

**Organisation.** Le prof a demandé que chacune travaille seule : j'ai donc joué les deux rôles. Le « PC de déploiement » est un dossier séparé de mon code, `D:\maintai-prod`, qui ne contient que `deploy/compose.yaml`, un `.env` écrit à la main et l'artefact `maintai-modele` du run du tag. L'« autre PC » est mon téléphone, sur le même Wi-Fi, qui joint l'API par l'adresse IPv4 Wi-Fi du PC (192.168.31.224), et non par `localhost`.

Sur le PC de déploiement (prénom du membre : Sabrine, dossier `D:\maintai-prod`), sortie de `docker compose ps` :

```
NAME                 IMAGE                                    COMMAND                  SERVICE   CREATED          STATUS          PORTS
maintai-prod-api-1   ghcr.io/sabrineloksairi/maintai:v0.5.0   "uvicorn maintai.api…"   api       17 minutes ago   Up 17 minutes   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
maintai-prod-ui-1    ghcr.io/sabrineloksairi/maintai:v0.5.0   "python -m streamlit…"   ui        17 minutes ago   Up 17 minutes   0.0.0.0:8501->8501/tcp, [::]:8501->8501/tcp
```

Au `docker compose up -d`, l'image n'a pas été construite mais téléchargée : `✔ Image ghcr.io/sabrineloksairi/maintai:v0.5.0 Pulled 29.6s` (capture `08_deploiement_compose_ps.png`).

| Essai, depuis un **autre** appareil (téléphone, même Wi-Fi) | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://192.168.31.224:8000/health` | `{"status":"ok","model_loaded":true}` (capture `09_health_telephone.jpeg`) |
| l'interface Streamlit | `http://192.168.31.224:8501` | « MaintAI · prédiction de panne », onglet Données : 5000 relevés, taux de panne 13.6 %, température moyenne 59.8 °C (capture `10_ui_telephone.jpeg`) |
| `simulate --url ... --hotter 15` (lancé depuis mon dossier de code, vers l'IP) | `http://192.168.31.224:8000` | `50 relevés envoyés à http://192.168.31.224:8000 : 16 alertes` |

Le titre de `/docs` : « MaintAI API 0.5.0 » (capture `11_docs_v0.5.0.png`).

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
50 relevés reçus, comparés à 5000 relevés d'entraînement
  temperature_c    écart  1.48   DÉRIVE
  vibration_mm_s   écart  0.06   ok
  load_pct         écart  0.02   ok
  runtime_hours    écart  0.12   ok
Dérive sur : temperature_c. Vérifiez les capteurs, puis réentraînez si besoin.
```

(capture `12_drift_conteneur.png` ; le message « Debug this Compose error with Gordon » qui suit vient seulement du code de sortie 1 de `drift`.)

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

Parce que le journal des prédictions n'a pas le même contenu. Au sprint 2, `logs/predictions.jsonl` contenait d'abord 50 relevés normaux, puis 50 relevés chauds : la moyenne des 100 relevés n'était décalée que d'environ 7,5 °C, d'où un écart de 0,76. Sur le PC de déploiement, le journal est neuf (dossier `logs/` vide au départ) et ne contient que les 50 relevés chauds : la moyenne est décalée de 15 °C, soit environ 1,5 écart-type (σ ≈ 10 °C), d'où 1,48. `drift` compare la moyenne de **tout** le journal : des relevés anciens « diluent » une dérive récente.

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | `ghcr.io/sabrineloksairi/maintai:v0.5.0` | 0.5.0 | non chronométrée : premier `up -d`, téléchargement de l'image 29,6 s puis démarrage des conteneurs en moins de 1 s |
| version 2 | `ghcr.io/sabrineloksairi/maintai:v0.5.1` | 0.5.1 | 39 s (téléchargement de la nouvelle image 33,4 s, puis redémarrage) |
| retour arrière | `ghcr.io/sabrineloksairi/maintai:v0.5.0` | 0.5.0 | 5 s (image déjà présente : seulement recréer les conteneurs) |

La durée est mesurée de la commande `docker compose up -d` jusqu'à la première réponse `"ok"` de `/health` (boucle `curl.exe` toutes les secondes). La version 0.5.1 a suivi le même chemin que la 0.5.0 : `__version__ = "0.5.1"`, pull request #8 verte, fusion, tag `v0.5.1`, run qui publie l'image. Captures `13_docs_v0.5.1.png` et `14_docs_retour_v0.5.0.png`.

Remarque : après le passage à 0.5.1, un test a échoué sur mon PC (`test_installed_version_matches_the_code` : `'0.5.0' == '0.5.1'`), car le package installé en mode éditable gardait l'ancienne version dans ses métadonnées. Un `pip install -e .` l'a corrigé (50 passed). La CI n'a pas ce problème : elle réinstalle tout à chaque run.

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

Il faut seulement Docker (et l'accès à ghcr.io), le fichier `compose.yaml` du dossier `deploy`, un `.env` écrit à la main (`MAINTAI_IMAGE` et la clé API), et les dossiers `models/` et `data/` de l'artefact `maintai-modele` produit par le run du tag ; `logs/` est créé par l'API. Il n'y a **ni** Python, **ni** environnement virtuel, **ni** code source, **ni** Git, **ni** `Dockerfile` : on ne construit rien, on télécharge l'image testée. La clé n'est pas dans l'image ni dans Git : seulement dans le `.env` de ce dossier.

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

| Critère | Notre chaîne (MLflow, DVC, Docker, Actions) | Kubeflow | Azure ML |
|---|---|---|---|
| Où ça tourne | Sur nos PC (MLflow, DVC, Docker) et sur les machines prêtées par GitHub (Actions) ; image dans ghcr.io | Sur un cluster Kubernetes (chez soi ou dans un cloud) : chaque étape est un conteneur | Dans le cloud Microsoft Azure : espace de travail, clusters de calcul gérés par Azure |
| Ce qu'il faut installer ou payer | Rien à payer pour un petit projet : outils gratuits, dépôt GitHub, minutes Actions offertes ; Docker Desktop sur les PC | Gratuit (open source) mais il faut installer et faire tourner un cluster Kubernetes, ce qui demande du temps et des compétences, et coûte des serveurs | Peu à installer (CLI `az ml`, SDK), mais on paie le calcul à la minute, le stockage et le service ; dépendance à Azure |
| Suivi des expériences | MLflow : paramètres, métriques, modèles, `data_md5` ; DVC pour les versions des données | Kubeflow Pipelines garde les runs et artefacts ; souvent couplé à MLflow ou aux métadonnées du pipeline | Intégré : runs, métriques, registre de modèles (compatible MLflow), jeux de données versionnés |
| Pipeline d'entraînement planifié | Pas vraiment : on lance `train` à la main ; Actions pourrait le faire (`schedule`), mais sans GPU ni gros volumes | Oui, c'est son cœur : pipelines Python (`@dsl.pipeline`), exécutions planifiées, étapes en parallèle sur le cluster | Oui : jobs (`az ml job create -f job.yml`) et pipelines planifiés sur des clusters qui démarrent et s'arrêtent tout seuls |
| Mise en service du modèle | Image Docker publiée sur ghcr.io par un tag, lancée avec `docker compose` sur une machine ; retour arrière en changeant une ligne du `.env` | KServe / services Kubernetes : mise à l'échelle automatique, déploiements progressifs | Points de terminaison gérés (« online endpoints ») : déploiement, mise à l'échelle et répartition du trafic entre versions |
| Surveillance | Journal des requêtes (`docker logs`), `/stats`, journal des prédictions et `python -m maintai.drift` écrits par nous | Outils Kubernetes (Prometheus, Grafana) à installer ; dérive à ajouter soi-même | Supervision intégrée (Azure Monitor) et surveillance de la dérive des données proposée par la plateforme |
| Quand ça vaut la complexité | Une petite équipe, un ou quelques modèles, des données qui tiennent sur un PC, un entraînement rapide | Beaucoup de modèles, réentraînement planifié, gros volumes, GPU, plusieurs équipes, et quelqu'un pour faire tourner le cluster | L'entreprise est déjà sur Azure, personne ne veut gérer de serveurs, et elle accepte de payer le calcul à la minute |

Pour MaintAI aujourd'hui, que recommandez-vous, et à partir de quand changeriez-vous d'avis ?

Je recommande de garder notre chaîne : un seul modèle, 5 000 relevés, un entraînement de quelques secondes, une petite équipe. Elle est gratuite, tout est dans le dépôt, et elle donne déjà les trois garanties demandées (tests à chaque pull request, dérive visible, version testée remplaçable en quelques secondes). Je changerais d'avis si MaintAI devait suivre beaucoup de machines ou de sites avec un modèle par type de machine, réentraîner automatiquement (par exemple chaque semaine ou dès qu'une dérive est détectée), traiter des volumes qui ne tiennent plus sur un PC ou demander des GPU, ou garantir une haute disponibilité. Le choix entre Kubeflow et Azure ML dépendrait alors de l'entreprise : Azure ML si elle est déjà sur Azure et ne veut pas gérer de serveurs, Kubeflow si elle a déjà un cluster Kubernetes et une équipe pour l'exploiter.

## 6. Décision : l'ADR 006

Dans `docs/adr/006-deploiement.md` : comment l'image et le modèle arrivent sur le PC de déploiement, et comment revenir en arrière. Résumez en deux phrases :

L'image est construite et testée par la CI, publiée sur ghcr.io seulement pour un tag `v*`, puis téléchargée par `docker compose up -d` sur le PC de déploiement, tandis que le modèle et les données de référence arrivent à part, par l'artefact `maintai-modele` du même run, montés en lecture seule. Pour revenir en arrière, on remet l'ancien tag dans la ligne `MAINTAI_IMAGE` du `.env` et on relance `docker compose up -d` (5 s mesurées, car l'image est déjà sur la machine) ; ce choix coûte un registre public, une copie manuelle du modèle et une installation sur une seule machine sans redondance.

## 7. Questions de compréhension

1. Intégration continue : que vérifie-t-elle, et que ne vérifie-t-elle pas ?
   Elle vérifie, sur une machine Linux neuve, que le projet s'installe à partir de `requirements.txt` (versions figées), que le style est respecté (`ruff check`), que les données et le modèle se produisent, que les 50 tests passent et que l'image Docker se construit. Elle ne vérifie pas que le modèle est bon sur les vraies machines, ni ce que les tests ne couvrent pas, ni que l'image démarre et répond une fois déployée (elle est seulement construite), ni la dérive des données en production.
2. Pourquoi l'image n'est-elle publiée que pour un tag `v*`, et pas à chaque push ?
   Un tag désigne une version choisie, testée et nommée (v0.5.0), qu'on peut déployer et retrouver plus tard pour revenir en arrière. Publier à chaque push remplirait le registre d'images intermédiaires sans nom clair, et la version en service ne correspondrait plus à une décision de livrer.
3. Le mot de passe de ghcr.io n'apparaît nulle part dans `ci.yml`. D'où vient-il ?
   De `secrets.GITHUB_TOKEN` : GitHub crée pour chaque run un jeton temporaire, valable seulement pendant ce run, avec les droits déclarés dans `permissions` (ici `packages: write`). Il est masqué dans les journaux et n'est écrit nulle part dans le dépôt.
4. `/health` répond `ok` mais les prédictions sont fausses. Lequel des trois niveaux de surveillance peut le voir ?
   Seul le troisième niveau, celui du modèle : le journal des prédictions (`logs/predictions.jsonl`) et `python -m maintai.drift`, qui montre que les relevés reçus ne ressemblent plus aux données d'entraînement. `/health` dit seulement que le service répond, et `/stats` ou les logs montrent des codes 200 rapides même quand les prédictions sont fausses.

## 8. Le rendu Git

- Pull requests du TP7 : #7 (starter, sprints 1 et 2 : https://github.com/Sabrineloksairi/app-intelligente/pull/7), #8 (projet déplacé dans `tp/tp7/loksairi`, version 0.5.1 : https://github.com/Sabrineloksairi/app-intelligente/pull/8), et la pull request finale #9 (compte rendu complet et ADR 006) : https://github.com/Sabrineloksairi/app-intelligente/pull/9
- La CI est verte sur la pull request : oui (#7 après le sprint 2, #8 et #9)
- Tags : `v0.5.0` et `v0.5.1` (images publiées sur ghcr.io) ; le tag `tp7` existe sur GitHub : oui, créé sur `main` juste après la fusion de la pull request #9
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non (ni `mlflow.db`, ni `.venv` ; le `.env` de déploiement est dans `D:\maintai-prod`, hors du dépôt)

## 9. Ce qui reste flou

Je ne sais pas encore bien comment faire arriver le modèle automatiquement sur la machine de déploiement : ici je télécharge l'artefact à la main, et il expire au bout de quelques semaines ; il faudrait peut-être le mettre dans un registre de modèles (MLflow) ou dans un stockage, et le récupérer au démarrage. Je me demande aussi comment déclencher un réentraînement quand `drift` signale une dérive, et comment remettre le journal des prédictions à zéro après, puisque des relevés anciens diluent une dérive récente. Enfin, la clé API est la même partout et écrite à la main dans `.env` : je ne vois pas encore comment la gérer proprement en production, ni comment éviter que l'API soit joignable par n'importe qui sur le Wi-Fi.

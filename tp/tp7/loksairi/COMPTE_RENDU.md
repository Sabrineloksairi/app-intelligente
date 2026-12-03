# Compte rendu · TP7 : intégration continue, surveillance et déploiement

**Groupe :** Sabrine Loksairi, Aya Haffari, Mohamed Amine Farih, Yasser Rais  ·  **Membre :** Sabrine Loksairi  ·  **Date :** 03/12/2026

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
ghcr.io/…/maintai:…
```

Sur le PC de déploiement (prénom du membre : …), sortie de `docker compose ps` :

```
(collez ici)
```

| Essai, depuis un **autre** PC | Adresse utilisée | Réponse |
|---|---|---|
| `GET /health` | `http://<IP>:8000/health` | |
| l'interface Streamlit | `http://<IP>:8501` | |
| `simulate --url ... --hotter 15` | | |

Sortie de `docker compose exec api python -m maintai.drift` sur le PC de déploiement :

```
(collez ici)
```

Pourquoi l'écart de `temperature_c` est-il plus grand ici qu'au sprint 2, pour des relevés aussi chauds ?

…

Mise à jour puis retour arrière :

| Étape | Valeur de `MAINTAI_IMAGE` | Version affichée dans `/docs` | Durée |
|---|---|---|---|
| version 1 | | | |
| version 2 | | | |
| retour arrière | | | |

Que faut-il sur le PC de déploiement ? Qu'est-ce qui n'y est **pas** ?

…

## 5. Comparaison : MLflow + Docker + GitHub Actions, Kubeflow, Azure ML

(à compléter)

## 6. Décision : l'ADR 006

(à compléter)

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

- Lien de la pull request : …
- La CI est verte sur la pull request : …
- Le tag `tp7` existe sur GitHub : …
- `git status` avant le commit : `.env`, `models/`, `logs/` ou `data/*.csv` apparaissaient-ils ? non

## 9. Ce qui reste flou

(à compléter)

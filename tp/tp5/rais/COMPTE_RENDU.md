# Compte rendu · TP5 : suivre les entraînements (MLflow) et versionner les données (DVC)
**Membres :** YASSER RAIS ·  **Date :** 19/11/2026 **heure : 11:52 AM**

> Remplissez chaque partie dans ce fichier, puis rendez-le avec la pull request du TP5.
> Collez les sorties du terminal entre les lignes ``` (trois accents graves).

---

## 1. Mise en place (dans `TP/TP5`)

Dernière ligne de `python -m pytest` après `pip install -r requirements.txt` et `pip install -e .` :

```
(à recoller : la sortie obtenue AVANT d'écrire log_run)
```

Quels tests échouent, et pourquoi ?

Les échecs se concentrent dans `tests/test_tracking.py` : `test_training_creates_a_run`, `test_run_records_metrics`, `test_run_records_data_version`, `test_run_stores_the_model` et `test_options_change_the_run`. La fonction `log_run` de `maintai/tracking.py` est encore vide, donc aucun run n'est enregistré et `mlflow.search_runs` ne renvoie rien (« aucun run MLflow : log_run n'a rien enregistré »). Comme `train.main()` passe par `log_run`, les tests d'entraînement peuvent aussi être touchés. Le reste (API, sécurité, CLI, client, données, package, interface) passe.

Avant `pip install -e .`, où pointait le package `maintai` installé dans l'environnement ? Et après ?

Avant, `maintai` renvoyait encore au dossier du TP4, où j'avais fait `pip install -e .` la séance précédente : Python chargeait l'ancienne version 0.2.0, qui ne contient pas `tracking.py`. Après la réinstallation, `pip show maintai` indique `Editable project location: C:\Users\...\session7\TP5` : le package pointe désormais sur le code du TP5, en version 0.3.0.

## 2. Sprint 1 : MLflow

Votre fonction `log_run` (`maintai/tracking.py`) :

```python
def log_run(params: dict, metrics: dict, model, X_example, data_path: Path) -> str:
    """Enregistre un entraînement : paramètres, version des données, métriques et modèle. Renvoie l'id du run."""
    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run() as run:
        mlflow.log_params(params)
        mlflow.log_param("data_md5", file_md5(data_path))
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(
            model,
            name="model",
            input_example=X_example,
            skops_trusted_types=TRUSTED_TYPES,
        )
    return run.info.run_id
```

Dernière ligne de `python -m pytest` à la fin du sprint 1 :

```
32 passed, 4 warnings in 17.43s
```

Vos runs (au moins quatre), relevés dans `mlflow ui` (mode « Model training ») :

| Commande | recall | precision | accuracy |
|---|---|---|---|
| `python -m maintai.train` | 0.750 | 0.622 | 0.904 |
| `python -m maintai.train --C 0.01` | 0.691 | 0.653 | 0.908 |
| `python -m maintai.train --threshold 0.2` | 0.838 | 0.543 | 0.882 |
| `python -m maintai.train --model forest` | 0.728 | 0.562 | 0.886 |
| `python -m maintai.train --model forest --threshold 0.2` | 0.831 | 0.479 | 0.854 |

(Pour comparaison, la baseline « jamais de panne » obtient 0.864 d'accuracy et 0.0 de recall. Tous les runs portent `n_train = 4000` et `data_md5 = 73e0b7cb…`.)

Quel run choisiriez-vous pour MaintAI, et pourquoi ? (Rappel : une panne manquée coûte plus cher qu'une fausse alerte.)

Mon choix se porte sur **la régression logistique avec C = 1.0 et un seuil de 0.2** (run `bdafb172049c4f9e87f6561dd1e0f72d`). C'est le run qui rate le moins de pannes : il en détecte 83,8 %, contre 75 % avec le seuil de 0.3. En échange, la precision (0.543) et l'accuracy (0.882) baissent un peu, ce qui signifie davantage de fausses alertes ; c'est un compromis acceptable, puisqu'une fausse alerte coûte moins cher qu'une panne ratée. Au même seuil, la random forest est moins bonne à la fois en recall et en precision : elle n'apporte rien. Quant au run de meilleure accuracy (C = 0.01), c'est justement celui qui manque le plus de pannes. Ici l'accuracy n'est pas un bon guide, puisque la baseline atteint déjà 86,4 % sans jamais détecter de panne.

Dans `mlflow ui`, ouvrez le modèle d'un run. Quelle version de scikit-learn est indiquée dans son `requirements.txt` ? Quel problème du TP4 cela règle-t-il ?

Le `requirements.txt` enregistré avec le modèle mentionne `scikit-learn==1.8.0`, ainsi que `numpy==2.4.4`, `pandas==3.0.2`, `scipy==1.17.1` et `skops==0.16.0`. Au TP4, charger un modèle `joblib` avec une autre version de scikit-learn provoquait un `InconsistentVersionWarning`, voire des prédictions fausses, et il fallait noter la version à la main dans `model_info.json`. MLflow règle ce problème : chaque modèle est stocké avec la liste exacte de ses dépendances (`requirements.txt`, `conda.yaml`, `python_env.yaml`), ce qui permet de reconstruire l'environnement adapté pour le charger.

Où MLflow enregistre-t-il les runs sur votre disque ? Ces fichiers vont-ils dans Git ? Pourquoi ?

Les paramètres, métriques et métadonnées sont stockés dans la base SQLite `mlflow.db`, à la racine de `TP5`. Les artefacts (le modèle `model.skops`, `MLmodel`, `requirements.txt`, les exemples d'entrée) sont rangés dans `mlruns/1/models/m-<id>/artifacts/`. Rien de tout cela ne va dans Git (tout est listé dans `.gitignore`) : ce sont des fichiers binaires et volumineux, qui s'accumulent à chaque entraînement et dépendent de la machine. Git sert à versionner du code, pas des résultats d'expériences. Pour partager des runs, il faudrait plutôt un serveur MLflow commun.

## 3. Sprint 2 : DVC

Contenu de `data/sensors.csv.dvc` après `dvc add data/sensors.csv` :

```
(à coller : sortie de cat data/sensors.csv.dvc)
outs:
- md5: 73e0b7cb3c6f795c70c3ddf970b99c15
  size: …
  hash: md5
  path: sensors.csv
```

Comparez la valeur `md5` de ce fichier au paramètre `data_md5` de votre dernier run MLflow. Que constatez-vous ?

Les deux empreintes sont identiques : `73e0b7cb3c6f795c70c3ddf970b99c15`. La fonction `file_md5` de `tracking.py` calcule le même MD5 que DVC. Le run MLflow et le fichier `.dvc` renvoient donc à la même version des données : on sait exactement sur quelles données chaque modèle a été entraîné.

Pourquoi `data/sensors.csv` ne va pas dans Git, alors que `data/sensors.csv.dvc` y va ?

Le CSV, ce sont les données elles-mêmes : un fichier lourd, qui change à chaque nouvelle version. Git le gérerait mal, car il conserverait indéfiniment toutes les copies successives. C'est DVC qui le stocke, d'abord dans son cache, puis dans le stockage distant. Le fichier `.dvc`, lui, tient en quelques lignes (md5, taille, chemin) : il sert de pointeur vers une version précise des données. En le commitant, chaque commit Git est associé à une version des données.

Après `python -m maintai.dataset --n 8000 --seed 7`, que dit `dvc status` ?

```
(à coller)
data\sensors.csv.dvc:
        changed outs:
                modified:           data\sensors.csv
```

DVC constate que le fichier ne correspond plus à l'empreinte enregistrée dans le `.dvc`. Pour valider la nouvelle version, il faut relancer `dvc add` puis commiter le `.dvc` mis à jour.

| Version | Commit Git (`git log --oneline`) | md5 (8 premiers caractères) | Nombre de lignes |
|---|---|---|---|
| v1 | … | 73e0b7cb | 5 001 (5 000 relevés + en-tête) |
| v2 | … | … | 8 001 (8 000 relevés + en-tête) |

Revenez à la v1 (`git checkout <commit> -- data/sensors.csv.dvc`, puis `dvc checkout`). Combien de lignes contient `data/sensors.csv` ? Puis revenez à la v2.

Le fichier compte de nouveau 5 001 lignes (5 000 relevés plus l'en-tête). `dvc checkout` va chercher dans le cache le fichier qui correspond au md5 du `.dvc` de la v1 et le remet dans `data/`. En revenant à la v2 (`git checkout HEAD -- data/sensors.csv.dvc`, puis `dvc checkout`), on retrouve les 8 001 lignes.

Supprimez `data/sensors.csv` et le dossier `.dvc/cache`, puis lancez `dvc pull`. Que se passe-t-il ?

`dvc pull` récupère dans le stockage distant (`C:/dvc-stockage`) le fichier correspondant au md5 inscrit dans le `.dvc`, le remet dans le cache, puis le replace dans `data/sensors.csv`. Les données réapparaissent à l'identique, avec le même md5. Elles sont donc bien sauvegardées en dehors du poste de travail, et le dépôt Git suffit à les retrouver.

## 4. Relier modèle et données

Entraînez un modèle sur la v2. Dans `mlflow ui`, comparez ce run à celui de la v1 avec les mêmes réglages :

| Run | data_md5 (8 caractères) | n_train | recall | precision |
|---|---|---|---|---|
| v1 | 73e0b7cb | 4000 | 0.750 | 0.622 |
| v2 | … | 6400 | … | … |

Peut-on dire que le modèle v2 est « meilleur » ? Pourquoi faut-il être prudent en comparant deux runs entraînés sur des données différentes ?

Pas sans précaution. Les deux modèles ne sont pas évalués sur le même jeu de test : celui de la v1 compte 1 000 lignes, celui de la v2 1 600, tirées avec une autre graine et peut-être avec une autre proportion de pannes. Un recall plus élevé pourrait simplement venir d'un jeu de test plus facile. Pour une comparaison honnête, il faudrait évaluer les deux modèles sur un même jeu de test, fixé et mis de côté. Seuls des runs ayant le même `data_md5` et le même jeu de test sont directement comparables, et c'est précisément le `data_md5` enregistré dans MLflow qui permet de repérer les autres cas.

## 5. Décision : l'ADR 004

La décision est rédigée dans `docs/adr/004-choix-du-modele.md`, sur le modèle de `docs/adr/000-modele.md`. Modèle retenu : **régression logistique, C = 1.0, seuil 0.2**. Run MLflow `bdafb172049c4f9e87f6561dd1e0f72d` (recall 0.838, precision 0.543, accuracy 0.882), entraîné sur les données `data_md5 = 73e0b7cb3c6f795c70c3ddf970b99c15` (v1, 5 000 lignes).

## 6. Questions de compréhension

1. Quelle différence entre Git, DVC et MLflow ? Que versionne chacun ?
   **Git** suit le code et les petits fichiers texte : sources, configuration, ADR, fichiers `.dvc`. **DVC** suit les données et les fichiers volumineux : il les place dans un cache et un stockage distant, et Git ne conserve que leur empreinte md5. **MLflow** suit les expériences : pour chaque entraînement, il garde les paramètres, les métriques, le modèle avec ses dépendances, et la version des données (`data_md5`). À eux trois, ils indiquent avec quel code (Git), sur quelles données (DVC) et avec quel résultat (MLflow) un modèle a été produit.
2. Pourquoi le stockage DVC est-il ajouté avec `--local` dans ce TP ? Que faudrait-il pour que tout le groupe partage les mêmes données ?
   L'option `--local` écrit la configuration du stockage dans `.dvc/config.local`, qui n'est pas commité. C'est logique ici : le chemin `C:/dvc-stockage` n'existe que sur ma machine, et chacun peut utiliser son propre chemin sans gêner les autres. Pour partager les données avec le groupe, il faudrait un stockage distant accessible à tous (S3, Google Drive, Azure Blob, serveur SSH ou dossier réseau partagé), déclaré sans `--local` dans `.dvc/config` et commité. Chaque membre aurait aussi besoin d'identifiants d'accès, à garder en dehors de Git.
3. Livrer un modèle, c'est trois choses (TP4). Lesquelles, et où sont-elles maintenant ?
   (1) **Le code** (prétraitement, prédiction, API) : versionné dans Git et installable comme package grâce à `pyproject.toml`. (2) **Le modèle entraîné** : stocké dans les artefacts MLflow (`mlruns/.../model.skops`, chargeable avec `runs:/<id>/model`), et aussi dans `models/model.joblib` pour l'API. (3) **L'environnement**, c'est-à-dire les versions exactes des bibliothèques : dans le `requirements.txt` du projet, et dans le `requirements.txt`, le `conda.yaml` et le `python_env.yaml` que MLflow enregistre avec chaque modèle. S'y ajoutent désormais les données d'entraînement, suivies par DVC et reliées au modèle par le `data_md5` du run.

## 7. Le rendu Git

- Lien de la pull request : …
- Le tag `tp5` existe sur GitHub : oui / non
- `git status` avant le commit : `mlflow.db`, `mlruns/`, `data/sensors.csv` ou `.dvc/cache` apparaissaient-ils ? Non : `mlflow.db`, `mlruns/` et `data/*.csv` sont listés dans `.gitignore`, et `.dvc/cache` est exclu par le `.gitignore` propre au dossier `.dvc/`.

## 8. Ce qui reste flou

…

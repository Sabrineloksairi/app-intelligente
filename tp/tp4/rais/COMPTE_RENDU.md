# Compte rendu · TP4 : MaintAI devient un package Python

**Groupe :** …  ·  **Membres :** Yasser Rais  ·  **Date :** 12/11/2026 12:15

## 1. Mise en place (dans `TP/TP4`, avec son propre `.venv`)

Dernière ligne de `python -m pytest` juste après `pip install -r requirements.txt` :

```text
=================== 2 failed, 25 passed, 1 warning in 2.97s ===================
```

Les deux échecs se trouvent dans les tests de l'interface :

- `tests/test_ui.py::test_ui_shows_the_data` : la métrique attendue est absente de l'application Streamlit (`at.metric` est vide ou ne contient pas la bonne valeur).
- `tests/test_ui.py::test_ui_shows_the_prediction` : après le clic sur le bouton, la métrique de prédiction n'apparaît pas, d'où un `IndexError`.

Seule l'exécution de l'interface Streamlit est en cause. Tous les autres tests (API, CLI, client, données, entraînement, packaging) passent.

## 2. Sprint 1 : `pyproject.toml` et `pip install -e .`

Sections `dependencies` et `[project.scripts]` :

```toml
dependencies = [
    "numpy>=2.0",
    "pandas>=2.2",
    "scikit-learn>=1.5",
    "joblib>=1.4",
    "httpx>=0.27",
]

[project.scripts]
maintai-predict = "maintai.cli:main"
```

`pytest` et `fastapi` ne font pas partie des dépendances obligatoires : on n'en a pas besoin pour utiliser le cœur du package ni la commande `maintai-predict`. Ils sont rangés dans des dépendances optionnelles : `dev` pour les tests, `api` pour faire tourner l'API FastAPI.

Les quatre premières lignes de `pip show maintai` :

```text
Name: maintai
Version: 0.2.0
Summary: Prédiction de panne à partir de relevés de capteurs
Home-page:
```

Dernière ligne de `python -m pytest` à la fin du sprint 1 :

```text
=================== 2 failed, 25 passed, 1 warning in 2.97s ===================
```

Les deux tests de l'interface échouent toujours ; l'installation du package ne les concerne pas.

Lancée depuis `%TEMP%`, donc hors du dossier du projet, la commande de prédiction affiche :

```text
Probabilité de panne : 95 % (ALERTE)
```

La commande `python -c "import maintai; print(maintai.__file__)"` affiche :

```text
C:\Users\…\TP4\maintai-starter-tp4\maintai\__init__.py
```

Le module est donc chargé depuis le dossier source `maintai\` du projet, et non depuis `site-packages` : c'est l'effet de l'installation éditable (`pip install -e .`).

Pour la même raison, une modification de `maintai/cli.py` est prise en compte immédiatement, sans réinstaller : l'installation éditable renvoie vers les fichiers source au lieu d'en placer une copie figée dans `site-packages`.

## 3. Sprint 2 : construire et installer le wheel

Contenu de `dist` après `python -m build` :

```text
maintai-0.2.0-py3-none-any.whl
maintai-0.2.0.tar.gz
```

Principaux fichiers du wheel :

```text
maintai/__init__.py
maintai/cli.py
maintai/client.py
maintai/config.py
maintai/data.py
maintai/dataset.py
maintai/predict.py
maintai/train.py
maintai/api/__init__.py
maintai/api/main.py
maintai/api/schemas.py
maintai/api/security.py
maintai-0.2.0.dist-info/METADATA
maintai-0.2.0.dist-info/WHEEL
maintai-0.2.0.dist-info/entry_points.txt
maintai-0.2.0.dist-info/top_level.txt
maintai-0.2.0.dist-info/RECORD
```

Ni le modèle, ni les tests, ni `ui/` ne s'y trouvent. La section `[tool.setuptools.packages.find]` n'inclut que les packages dont le nom commence par `maintai`. Le modèle reste donc un fichier à fournir à part, et les tests comme l'interface ne sont pas distribués avec le package.

Essais dans un environnement vierge (`%TEMP%\essai`) :

| Étape | Ce qui s'affiche |
|---|---|
| sans `MAINTAI_MODELS_DIR` | `Modèle introuvable : ...\site-packages\models\model.joblib`, puis un message conseillant d'entraîner le modèle ou de définir `MAINTAI_MODELS_DIR` ; code retour 1 |
| avec `MAINTAI_MODELS_DIR` vers `models` | `Probabilité de panne : 95 % (ALERTE)` |
| après `pip install scikit-learn==1.8.0` | `Probabilité de panne : 95 % (ALERTE)` ; la version installée est maintenant celle du modèle |

`InconsistentVersionWarning` s'affiche quand on charge un modèle scikit-learn avec une version différente de celle qui l'a entraîné. La version d'origine est notée dans `models/model_info.json` :

```json
"sklearn_version": "1.8.0"
```

## 4. Questions de compréhension

1. `requirements.txt` fige, avec des versions exactes, tout l'environnement du projet : ML, API, interface, tests et outils de packaging. Dans `pyproject.toml`, la liste `dependencies` ne contient que ce dont le package installé a besoin, avec des versions minimales ; les extras (`api`, `ui`, `dev`) ajoutent les fonctionnalités facultatives.

2. Avec `pip install -e .`, le package reste lié aux fichiers source : toute modification est visible tout de suite. `pip install dist\maintai-0.2.0-py3-none-any.whl` installe au contraire une copie figée du code, telle qu'elle était au moment du build.

3. Un point d'entrée relie une commande du terminal à une fonction Python. La ligne `maintai-predict = "maintai.cli:main"` indique à pip de créer un exécutable `maintai-predict.exe` dans le dossier `Scripts` de l'environnement (par exemple `.venv\Scripts\maintai-predict.exe`), qui appelle `maintai.cli.main`.

## 5. Le rendu Git

- Lien de la pull request : …
- Le tag `tp4` existe sur GitHub : oui / non
- `git status` avant le commit : …

`python -m build` crée localement les dossiers `build/`, `dist/` et `maintai.egg-info/`. Ils doivent figurer dans `.gitignore` et ne pas être commités.

## 6. Ce qui reste flou

Les deux tests de l'interface échouent encore alors que tout le reste passe ; leur comportement semble dépendre de la version de Streamlit et du contexte d'exécution. De même, l'apparition de `InconsistentVersionWarning` dépend de la version de scikit-learn effectivement installée au moment du chargement.

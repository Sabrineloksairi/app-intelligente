# LivrAI – prédiction de retard de livraison

Projet du groupe (sujet 7). Chaque matin, le planificateur importe les commandes du jour. LivrAI estime le risque de retard de chacune et propose une action. Le planificateur accepte ou refuse.

Document de référence : [docs/etude-de-conception.md](docs/etude-de-conception.md). Le fichier `etude-de-conception.md` de ce dossier est l'ancienne étude des TP et ne concerne pas ce projet.

## Installer

Avec Python 3.11, depuis `projet/` :

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## Données

Le CSV (environ 90 Mo) n'est pas dans Git.

1. Télécharger le jeu DataCo Smart Supply Chain sur [Mendeley Data](https://data.mendeley.com/datasets/8gx2fvg2k6/5) (licence CC BY 4.0) ou sur [Kaggle](https://www.kaggle.com/datasets/shashwatwork/dataco-smart-supply-chain-for-big-data-analysis), où le fichier est identique.
2. Placer `DataCoSupplyChainDataset.csv` dans `projet/data/`.
3. Vérifier que c'est la bonne version : `dvc status` ne doit pas signaler ce fichier comme modifié. Le fichier `.dvc` commité contient son empreinte ; aucun stockage DVC partagé n'est configuré, donc `dvc pull` ne le télécharge pas.

Sans ce fichier, on peut tout essayer avec des données inventées. Leurs scores n'ont aucune valeur pour le rapport :

```bash
python -m livrai.demo
python -m livrai.train --demo
```

## Entraîner

```bash
dvc repro                                  # gradient boosting, seulement si les données ou le code ont changé
python -m livrai.train                     # la même chose, à chaque fois
python -m livrai.train --modele logreg     # régression logistique
mlflow ui --backend-store-uri sqlite:///mlflow.db     # comparer les runs : http://localhost:5000
```

Chaque entraînement remplace le contenu de `models/` : terminer par le modèle à servir. `models/metrics.json` donne les mesures sur le test, les deux baselines et les critères C1 à C3. `python src/baseline.py` recalcule les baselines seules. `python src/essais_modele.py` refait les essais d'amélioration et la figure du [rapport](docs/rapport.md).

## Lancer

```bash
cp .env.example .env                       # Windows : copy ; puis changer la clé
docker compose up --build                  # API : 8000, interface : 8501
```

Sans Docker, dans deux terminaux :

```bash
uvicorn livrai.api.main:app --reload --env-file .env
python -m streamlit run ui/app.py
```

Dans le terminal, sans API ni navigateur (après `pip install -e .`) :

```bash
livrai-predict exemples/commandes_du_jour.csv
```

La page web `web/index.html` estime une commande isolée. La servir sur le port 5500, le seul autorisé par CORS, puis ouvrir http://localhost:5500 :

```bash
python -m http.server 5500 -d web
```

L'interface accepte `exemples/commandes_du_jour.csv` (données inventées). Déploiement complet : [docs/deploiement.md](docs/deploiement.md).

| Route | Clé `X-API-Key` | Rôle |
|---|---|---|
| `GET /health` | non | état de l'API et du modèle |
| `GET /stats` | non | nombre de requêtes, erreurs et durée moyenne |
| `POST /v1/predict` | oui | une commande |
| `POST /v1/predict/batch` | oui | 500 commandes au maximum |
| `POST /v1/decisions` | oui | garder la décision du planificateur |
| `POST /v1/question` | oui | bonus : une question sur les procédures |
| `POST /v1/reindex` | administrateur | relire `corpus/` sans redémarrer l'API |

## Assistant sur les procédures (bonus)

L'onglet « Procédures » répond à partir des documents fictifs de `corpus/` et cite ses sources. Il faut [Ollama](https://ollama.com), lancé sur le PC. Le reste de l'application fonctionne sans lui.

```bash
ollama pull qwen2.5:3b
ollama pull qwen3-embedding:0.6b
python -m livrai.rag.index                 # après chaque changement de corpus/, puis redémarrer l'API
python -m livrai.rag.answer "Que faire si un colis First Class est bloqué ?"
python -m livrai.rag.evaluate              # critère C5
```

Un autre modèle se choisit avec `LIVRAI_LLM_MODEL` dans `.env`. Un document qui commence par `<!-- acces: admin -->` n'est lisible qu'avec la clé `LIVRAI_ADMIN_KEY`.

## Surveiller

```bash
curl http://localhost:8000/stats
python -m livrai.drift                     # commandes reçues comparées à l'entraînement (--demo : données inventées)
LIVRAI_API_KEY=... python -m livrai.simulate --mode "First Class"     # provoquer une dérive, pour essayer
```

## Tester

```bash
ruff check livrai tests ui src
pytest                                     # sans le vrai CSV
```

## Organisation

```
livrai/     config, data (préparation), metrics (coût, seuil, critères), train, tracking (MLflow),
            predict (action et explication), api/, rag/ (assistant), client, bench (critère C4), demo (données inventées),
            cli (commande livrai-predict), drift (dérive), importance (variables qui comptent), simulate (commandes d'essai)
ui/         interface Streamlit · web/ : page HTML/JavaScript
deploy/     Compose pour une autre machine, avec l'image publiée
src/        scripts d'analyse : baselines de la conception, essais d'amélioration du modèle
corpus/     procédures logistiques fictives · rag_eval/ : questions de test
docs/       conception, rapport, fiche du modèle, déploiement, décisions (adr/), résultats des essais
```

Données : Constante, F., Silva, F., Pereira, A. (2019). *DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS*. Mendeley Data, V5. doi:10.17632/8gx2fvg2k6.5 – licence CC BY 4.0.

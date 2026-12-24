# Procédure de déploiement de LivrAI

## Prérequis

- Docker avec Docker Compose (Docker Desktop sous Windows).
- Le dossier `projet/` du dépôt.
- Un modèle entraîné dans `projet/models/` (`model.joblib` et `model_info.json`) : voir le [README](../README.md). Ne charger qu'un `model.joblib` produit par le groupe : ce format peut exécuter du code à l'ouverture.

## Installer

Depuis `projet/` :

```bash
cp .env.example .env        # Windows : copy .env.example .env
# ouvrir .env et remplacer LIVRAI_API_KEY par une vraie clé, par exemple celle affichée par :
python -c "import secrets; print(secrets.token_urlsafe(32))"
mkdir -p logs index         # Windows : mkdir logs, puis mkdir index
docker compose up --build -d
```

## Vérifier

```bash
docker compose ps                       # api et ui : healthy
curl http://localhost:8000/health       # "modele_charge": true
```

- `donnees_modele` doit valoir `DataCoSupplyChainDataset.csv`. S'il indique « INVENTÉES », c'est le modèle de démonstration.
- Documentation de l'API : http://localhost:8000/docs
- Interface : http://localhost:8501, avec la clé de `.env`. Le fichier `exemples/commandes_du_jour.csv` permet d'essayer.
- Temps de réponse (critère C4), avec les bibliothèques Python installées : `LIVRAI_API_KEY=... python -m livrai.bench`

Les ports ne sont ouverts que sur la machine elle-même. Pour un accès depuis le réseau, passer par un serveur HTTPS devant l'API et l'interface.

## Sur une autre machine, sans le code

1. Publier l'image, depuis `main` : `git tag livrai-v1.0`, puis `git push origin livrai-v1.0`. GitHub Actions teste le projet et envoie l'image sur `ghcr.io/<compte>/livrai:v1.0`. Le tag `v1.0` marque le rendu du projet : il lance les workflows des TP, mais ne publie pas l'image de LivrAI.
2. Copier sur la machine `deploy/compose.yaml`, `deploy/.env.example` (renommé `.env`, avec une vraie clé), `models/`, et `corpus/` pour l'assistant.
3. Si l'image est privée, se connecter d'abord avec `docker login ghcr.io`.
4. Lancer `docker compose up -d`. Pour revenir en arrière, remettre l'ancienne version dans `LIVRAI_IMAGE` et relancer.

## Assistant sur les procédures (facultatif)

Installer Ollama sur la machine, télécharger les deux modèles et construire l'index (voir le [README](../README.md)), puis `docker compose restart api`. Avec `LIVRAI_ADMIN_KEY` dans `.env`, `POST /v1/reindex` reconstruit l'index sans redémarrage. `/health` doit indiquer `"procedures_indexees": true`. Sous Linux, Ollama doit accepter les connexions des conteneurs : le lancer avec `OLLAMA_HOST=0.0.0.0` et bloquer le port 11434 depuis l'extérieur avec le pare-feu.

## Mettre à jour le modèle

1. Garder l'ancien : copier `models/` dans `models-AAAA-MM-JJ/`, hors de Git.
2. Entraîner : `python -m livrai.train`, puis lire `models/metrics.json`. Si `promu` vaut `false` dans `model_info.json`, les critères de la conception ne sont pas tous atteints : ne pas mettre ce modèle en service sans accord du responsable logistique.
3. Recharger : `docker compose restart api`, puis vérifier `/health`.

## Revenir en arrière

- **Modèle** : remettre l'ancien contenu dans `models/`, puis `docker compose restart api`.
- **Code** : `git switch --detach <commit précédent>`, puis `docker compose up --build -d`.

## Surveiller et arrêter

- `docker compose logs -f api` : une ligne par requête, avec le code et la durée.
- `logs/predictions.jsonl` et `logs/decisions.jsonl` : prédictions et décisions du planificateur, sans donnée personnelle.
- `curl http://localhost:8000/stats` : nombre de requêtes, erreurs et durée moyenne depuis le démarrage.
- `python -m livrai.drift` : signale une dérive des commandes reçues. À lancer sur un PC qui a le CSV d'entraînement, avec le dossier `logs/` de l'API.
- `docker compose down` : tout arrêter. Les modèles et les journaux restent sur le disque.

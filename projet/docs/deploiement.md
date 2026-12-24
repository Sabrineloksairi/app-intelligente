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

## Assistant sur les procédures (facultatif)

Installer Ollama sur la machine, télécharger les deux modèles et construire l'index (voir le [README](../README.md)), puis `docker compose restart api`. `/health` doit indiquer `"procedures_indexees": true`. Sous Linux, Ollama doit accepter les connexions des conteneurs : le lancer avec `OLLAMA_HOST=0.0.0.0` et bloquer le port 11434 depuis l'extérieur avec le pare-feu.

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
- `docker compose down` : tout arrêter. Les modèles et les journaux restent sur le disque.

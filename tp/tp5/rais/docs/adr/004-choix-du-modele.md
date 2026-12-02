# ADR 004 : choix du modèle et du seuil d'alerte de MaintAI

**Date : 19/11/2026 · Auteurs : YASSER RAIS  11:52**

## Contexte
MaintAI doit repérer les machines sur le point de tomber en panne. Une panne non détectée (faux négatif) coûte beaucoup plus cher qu'une fausse alerte (faux positif) : d'un côté un arrêt imprévu de la production, de l'autre une inspection pour rien.
Le **recall** est donc le critère principal, à condition que la precision reste suffisante pour ne pas submerger les techniciens d'alertes. Tous les runs comparés ont été entraînés sur la même version des données (v1, `data_md5 = 73e0b7cb…`, 4 000 relevés pour l'entraînement et 1 000 pour le test) et enregistrés dans MLflow.

## Options étudiées
| Run | Modèle | Seuil | recall | precision | accuracy |
|---|---|---|---|---|---|
| A | logreg, C=1.0 | 0,3 | 0,750 | 0,622 | 0,904 |
| B | logreg, C=0.01 | 0,3 | 0,691 | 0,653 | 0,908 |
| C | logreg, C=1.0 | **0,2** | **0,838** | 0,543 | 0,882 |
| D | forest (200 arbres) | 0,3 | 0,728 | 0,562 | 0,886 |

1. **Forêt aléatoire (D)** : à seuil égal, elle fait moins bien que la régression logistique (A) en recall et en precision, tout en étant plus lourde et moins explicable. Écartée.
2. **Régression logistique, C=0.01 (B)** : meilleure accuracy, mais plus faible recall ; c'est elle qui rate le plus de pannes. Écartée.
3. **Régression logistique, seuil 0,3 (A)** : un compromis correct, mais une panne sur quatre échappe au modèle.
4. **Régression logistique, seuil 0,2 (C)** : recall de 0,84, et à peu près une alerte sur deux correspond à une vraie panne.

## Décision
Le modèle retenu est la **régression logistique (C = 1.0) avec un seuil d'alerte de 0,2** (run C).
- Identifiant du run MLflow : `bdafb172049c4f9e87f6561dd1e0f72d`
- Données : `data_md5 = 73e0b7cb3c6f795c70c3ddf970b99c15` (v1, 5 000 relevés)

Ce choix découle directement de la contrainte du projet : rater une panne coûte plus cher que déclencher une fausse alerte. Par rapport au seuil de 0,3, ce réglage permet de détecter environ 9 pannes de plus sur 100.

## Conséquences
- En contrepartie, les fausses alertes augmentent (precision de 0,54 au lieu de 0,62), et avec elles les inspections inutiles. Cette charge devra être mesurée sur le terrain.
- Le seuil est enregistré dans `models/model_info.json` au moment de l'entraînement, et c'est là que l'API le lit. Pour le changer, il faut relancer l'entraînement avec `--threshold` (ou `MAINTAI_THRESHOLD`) ; modifier la variable d'environnement de l'API ne suffit pas.
- Le modèle est rattaché à une version précise des données (`data_md5`). Un modèle réentraîné sur une nouvelle version (v2, `31ef5ebb…`) ne pourra remplacer celui-ci qu'après une comparaison sur le même jeu de test.
- Le modèle enregistré dans MLflow embarque la liste exacte de ses dépendances (scikit-learn 1.8.0).

# ADR 000 : Choix du modèle et du seuil d'alerte de MaintAI

**Date : 19/11/2026 · Auteurs : YASSER RAIS  11:52**

## Contexte
MaintAI doit anticiper les pannes de machines à partir de quatre capteurs : température, vibration, charge et heures de fonctionnement. Les pannes sont rares : elles ne représentent que 13,6 % des relevés, si bien qu'une baseline qui ne prédit jamais de panne atteint 86,4 % d'accuracy avec un recall nul. Comme **rater une panne coûte plus cher que déclencher une fausse alerte**, le modèle et le seuil doivent être choisis en priorité sur le **recall**, et non sur l'accuracy.

Données utilisées : `data/sensors.csv` v1, 5 000 lignes (4 000 pour l'entraînement, 1 000 pour le test), `data_md5 = 73e0b7cb3c6f795c70c3ddf970b99c15`.

## Options étudiées
Runs MLflow de l'expérience `maintai`, tous sur les mêmes données :

| Run | Modèle | C | Seuil | recall | precision | accuracy |
|---|---|---|---|---|---|---|
| `b3b93324` | logreg | 1.0 | 0.3 | 0.750 | 0.622 | 0.904 |
| `ecf96e36` | logreg | 0.01 | 0.3 | 0.691 | 0.653 | 0.908 |
| `bdafb172` | logreg | 1.0 | **0.2** | **0.838** | 0.543 | 0.882 |
| `9a0c4aaa` | forest (200 arbres) | – | 0.3 | 0.728 | 0.562 | 0.886 |
| `e84c84f2` | forest (200 arbres) | – | 0.2 | 0.831 | 0.479 | 0.854 |

1. **Régression logistique, C = 1.0, seuil 0.3** (réglage par défaut). Points forts : la meilleure accuracy parmi les réglages à C = 1.0, une precision correcte, un modèle simple et rapide. Point faible : une panne sur quatre passe inaperçue.
2. **Régression logistique, C = 0.01** (régularisation plus forte). Point fort : la meilleure precision, donc le moins de fausses alertes. Point faible : le recall le plus bas (31 % de pannes manquées), incompatible avec la contrainte métier.
3. **Régression logistique, C = 1.0, seuil 0.2**. Point fort : le meilleur recall (83,8 %), avec une precision encore acceptable (54 % des alertes correspondent à de vraies pannes). Point faible : davantage de fausses alertes, donc d'interventions inutiles.
4. **Random forest, seuil 0.3 ou 0.2**. Point fort : elle peut capter des relations non linéaires. Points faibles : à seuil égal, elle fait moins bien que la régression logistique en recall **comme** en precision ; elle est aussi plus lourde, moins lisible, et sa sauvegarde exige de déclarer des types de confiance (`skops_trusted_types`).

## Décision
Le choix se porte sur la **régression logistique (C = 1.0) avec un seuil d'alerte de 0.2** : run MLflow **`bdafb172049c4f9e87f6561dd1e0f72d`**, entraîné sur les données **`data_md5 = 73e0b7cb…`** (v1).
Raison principale : c'est le meilleur recall de tous les essais (0.838, contre 0.750 avec le seuil par défaut). Puisqu'une panne manquée coûte plus cher qu'une fausse alerte, on accepte une baisse de precision (0.543) et d'accuracy (0.882, toujours au-dessus des 0.864 de la baseline). La random forest n'apporte aucun gain qui compenserait sa complexité.

## Conséquences
- **Ce qui devient plus simple** : le modèle est léger, rapide et explicable, puisqu'on peut lire ses coefficients. Le run MLflow fige la version de scikit-learn (1.8.0) et des autres dépendances, et le `data_md5` relie le modèle à la version exacte des données suivie par DVC : le modèle est reproductible par n'importe qui.
- **Ce qui devient plus difficile** : les fausses alertes seront plus fréquentes (environ une sur deux). Il faut prévenir les équipes de maintenance pour éviter qu'elles finissent par ignorer les alertes.
- **Ce qu'il faut configurer** : l'entraînement doit se faire avec `--threshold 0.2` (ou `MAINTAI_THRESHOLD=0.2`), faute de quoi le seuil par défaut de 0.3 s'applique. Le seuil est enregistré dans `models/model_info.json`, et c'est là que l'API va le lire.
- **Ce qu'il faut surveiller** : le recall en production, ainsi que le rapport entre fausses alertes et pannes évitées. Si les données changent (nouvelle version DVC, donc nouveau `data_md5`), la comparaison doit être refaite avec les mêmes réglages avant de maintenir cette décision.

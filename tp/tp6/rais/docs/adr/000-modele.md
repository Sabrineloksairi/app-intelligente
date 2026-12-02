# ADR 000 : choisir le modèle de prédiction de panne

Date : 26/11/2026 · Auteurs : YASSER RAIS  Heure: 11:25am

## Contexte

MaintAI doit prévenir quand une machine risque de tomber en panne, à partir de quatre mesures : température, vibration, charge et heures de fonctionnement. Les pannes sont peu fréquentes (13,6 % des relevés). Comme rater une panne coûte plus cher qu'une fausse alerte, le rappel est plus important que l'exactitude.

## Options étudiées

Résultats sur le même jeu de test (1 000 relevés), avec un seuil d'alerte de 0,3 :


| Modèle                                | Exactitude | Rappel    | Précision | Taille du fichier |
| -------------------------------------- | ---------- | --------- | ---------- | ----------------- |
| Baseline (toujours « pas de panne ») | 0,864      | 0,000     | —         | —                |
| Régression logistique (C = 1,0)       | **0,904**  | **0,750** | **0,622**  | 1,7 Ko            |
| Forêt aléatoire (200 arbres)         | 0,886      | 0,728     | 0,562      | 8,5 Mo            |

1. **Régression logistique**, précédée d'un `StandardScaler` dans le même pipeline.
   - Points forts : elle obtient les meilleurs scores sur les trois métriques ; le fichier ne pèse que 1,7 Ko et se charge instantanément ; ses coefficients se lisent facilement (par exemple, plus la vibration augmente, plus le risque monte).
   - Point faible : sa frontière de décision est linéaire ; elle pourrait passer à côté d'interactions entre variables si les données réelles en comportent.
2. **Forêt aléatoire**.
   - Point fort : elle capte d'elle-même les effets non linéaires et les interactions, sans qu'on ait à les construire.
   - Points faibles : elle fait moins bien sur nos données (rappel 0,728, précision 0,562) et son fichier est environ 5 000 fois plus lourd ; elle se charge plus lentement et s'explique plus difficilement.

## Décision

Le modèle conservé est la **régression logistique (C = 1,0) avec un seuil d'alerte de 0,3**. Elle offre le meilleur rappel, ce qui répond à la contrainte principale du projet : ne pas laisser passer de panne. Elle dépasse la baseline de 75 points de rappel tout en restant simple à déployer et à expliquer. Le seuil de 0,3, inférieur au 0,5 par défaut, va dans le même sens : il favorise le rappel, au prix de quelques fausses alertes supplémentaires.

## Conséquences

- La légèreté du modèle simplifie sa livraison, que ce soit par le volume Docker du TP6, avec le wheel du TP4 ou via un dossier `MAINTAI_MODELS_DIR` sur une autre machine.
- Le contrat d'entrée est figé : quatre colonnes, dans l'ordre défini par `FEATURES`, et enregistrées dans `model_info.json`.
- Le modèle doit être chargé avec la version de scikit-learn qui l'a produit (1.8.0) ; il faudra y faire attention à chaque mise à jour des dépendances.
- Les données actuelles sont synthétiques. Avec de vraies données, il faudra refaire la comparaison (les runs MLflow permettent de rejouer les deux options), car la forêt pourrait alors prendre l'avantage.
- Si le rappel se révèle insuffisant sur le terrain, la première chose à essayer est de baisser le seuil (`--threshold`), avant d'envisager un autre modèle.

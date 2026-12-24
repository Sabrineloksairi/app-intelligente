# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 24/12/2026 · Équipe : Aya Haffari

## Ce que fait le modèle
MaintAI reçoit un relevé de quatre capteurs d'une machine et rend une probabilité de panne, entre 0 et 1. Quand cette probabilité atteint le seuil, il déclenche une alerte ; c'est ensuite un technicien ou le chef d'équipe qui décide d'intervenir ou non. Le modèle est une régression logistique (scikit-learn, `C = 1.0`) sur des variables standardisées.

## Données
- **Origine** : données **synthétiques**, générées par `python -m maintai.dataset` (graine 42). Aucune vraie machine n'a été mesurée.
- **Taille** : 5 000 relevés, découpés en 4 000 pour l'entraînement et 1 000 pour le test, avec la même part de pannes dans les deux.
- **Variables**, avec les plages vues à l'entraînement :

| Variable | Ce qu'elle mesure | Plage |
|---|---|---|
| `temperature_c` | température du moteur (°C) | 28,6 à 94,5 |
| `vibration_mm_s` | vitesse de vibration (mm/s) | 0,02 à 22,23 |
| `load_pct` | charge (% de la capacité nominale) | 20 à 100 |
| `runtime_hours` | heures de fonctionnement cumulées (h) | 3 à 20 000 |

- **Cible** : `failure` (1 = panne), vraie pour 13,6 % des relevés.

## Performances
Sur les 1 000 relevés de test, dont 136 pannes, au seuil 0,15 :

| Mesure | MaintAI | « Jamais de panne » |
|---|---|---|
| rappel | 0,875 | 0 |
| précision | 0,500 | 0 (aucune alerte) |
| F1 | 0,636 | 0 |
| exactitude | 0,864 | 0,864 |
| coût | 348 500 DH | 1 360 000 DH |

L'exactitude est la même pour les deux : elle ne montre pas la différence. MaintAI voit 119 pannes sur 136, l'autre méthode aucune.

## Seuil d'alerte
Seuil utilisé : 0,15

Il est le moins cher des 19 seuils essayés (de 0,05 à 0,95), avec 10 000 DH par panne ratée et 1 500 DH par fausse alerte (voir l'ADR 009). Sur 1 000 relevés, il donne 238 alertes, dont 119 fausses, et laisse passer 17 pannes. L'ancien seuil de 0,30 coûtait 433 000 DH.

## Ce qui compte pour le modèle
| Variable | Coefficient (par écart-type) | Permutation (baisse de l'average precision) |
|---|---|---|
| `vibration_mm_s` | 2,164 | 0,519 |
| `temperature_c` | 1,370 | 0,171 |
| `load_pct` | 1,248 | 0,162 |
| `runtime_hours` | 0,718 | 0,055 |

Les deux méthodes donnent le même ordre. Pour une alerte, `POST /v1/explain` montre ce que chaque variable ajoute ou retire au logit, de la plus forte à la plus faible. Cela explique le calcul du modèle, pas la cause physique de la panne.

## Limites
- **Données synthétiques** : ces chiffres ne disent rien des performances sur de vraies machines.
- **Une alerte sur deux est fausse** au seuil choisi, et 17 pannes sur 136 passent encore.
- **Coût un peu optimiste** : le seuil a été choisi sur le jeu de test qui sert aussi à mesurer le coût.
- **Variables absentes** : le modèle ne connaît ni le type de machine, ni l'historique des pannes, ni la date du dernier entretien. Il juge un relevé isolé, pas une évolution.
- **Hors des plages d'entraînement** : l'API accepte par exemple 100 000 heures ou 50 mm/s, valeurs que le modèle n'a jamais vues. Sa probabilité n'y est pas fiable.

## Usage prévu
**À faire** : aider l'atelier à choisir les machines à contrôler en premier, avec une personne qui décide.

**À ne pas faire** : arrêter une machine automatiquement, remplacer les contrôles de sécurité ou l'entretien prévu, ou conclure qu'une machine sans alerte est sûre. Avant un usage réel, il faut réentraîner et réévaluer le modèle sur les données de l'atelier.

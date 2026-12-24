# Fiche du modèle : MaintAI, prédiction de panne

Version : 1.0.0 · Date : 24/12/2026 · Équipe : Sabrine Loksairi (groupe app-intelligente)

## Ce que fait le modèle
Le modèle reçoit un relevé de capteurs d'une machine (température, vibration, charge, heures de fonctionnement) et rend une
probabilité de panne entre 0 et 1, plus une alerte quand cette probabilité atteint le seuil. Il ne décide de rien : l'alerte est
transmise au chef d'équipe, qui décide d'inspecter ou d'arrêter la machine. C'est une régression logistique sur des variables
standardisées (pipeline scikit-learn `StandardScaler` + `LogisticRegression`).

## Données
Données **synthétiques**, générées par `maintai/dataset.py` (graine 42) : 5 000 relevés, aucune donnée réelle d'atelier.
Les quatre variables : `temperature_c` (°C), `vibration_mm_s` (mm/s), `load_pct` (% de la capacité nominale),
`runtime_hours` (heures cumulées). La cible `failure` vaut 1 pour une panne : 13,6 % des relevés.
Découpage stratifié : 4 000 relevés d'entraînement, 1 000 de test.

## Performances
Sur le jeu de test (1 000 relevés, 136 pannes), au seuil choisi de 0,15 :

| | Rappel | Précision | F1 | Exactitude |
|---|---|---|---|---|
| MaintAI (seuil 0,15) | 0,875 | 0,500 | 0,636 | 0,864 |
| « Jamais de panne » | 0,000 | 0,000 | 0,000 | 0,864 |

L'exactitude est la même que celle de la baseline : elle ne sert pas à juger ce modèle. Ce qui compte, c'est que le modèle
voit 119 pannes sur 136, quand la baseline n'en voit aucune. Mesures sans seuil : AUC ≈ 0,944, average precision ≈ 0,76.

## Seuil d'alerte
Seuil utilisé : 0,15

Le seuil est choisi par le coût (ADR 009) : une panne ratée coûte 10 000 DH, une fausse alerte 1 500 DH. Sur les seuils de
0,05 à 0,95, le moins cher est 0,15 : 348 500 DH pour 1 000 relevés, contre 433 000 DH au seuil précédent de 0,3 et
459 500 DH au seuil du meilleur F1 (0,35). Le seuil théorique, si les probabilités étaient parfaitement calibrées, vaut
1 500 / (1 500 + 10 000) = 0,130. Prix à payer : environ 238 alertes pour 1 000 relevés, dont une sur deux est une fausse alerte.

## Ce qui compte pour le modèle
Ordre des variables, identique avec les deux méthodes :
1. `vibration_mm_s` (coefficient 2,164 ; permutation 0,519)
2. `temperature_c` (1,370 ; 0,171)
3. `load_pct` (1,248 ; 0,162)
4. `runtime_hours` (0,718 ; 0,055)

Toutes les variables augmentent le risque. La route `POST /v1/explain` donne, pour une alerte, la base (logit d'un relevé
moyen, −3,728) et la contribution de chaque variable, triée de la plus forte à la plus faible : base + contributions = logit, et
sigmoïde(logit) = la probabilité de `/v1/predict`. Ces explications décrivent le modèle, pas la cause physique de la panne.

## Limites
- Les données sont synthétiques : la règle de panne est inventée, les performances sur un vrai atelier sont inconnues.
- Quatre variables seulement : pas de type de machine, de pression, de bruit, d'historique d'entretien ni de lubrification.
- Hors des plages vues à l'entraînement (ex. 120 °C ou 40 mm/s), la régression logistique extrapole sans prévenir.
- Les probabilités ne sont pas vérifiées comme calibrées : le seuil mesuré (0,15) diffère du seuil théorique (0,130).
- Le seuil dépend des coûts choisis (10 000 / 1 500 DH) : si ces coûts changent, il faut refaire l'évaluation.
- Le modèle ne voit qu'un relevé à la fois, pas une tendance dans le temps.

## Usage prévu
Aide à la décision pour prioriser les inspections de maintenance préventive : signaler les machines à vérifier en premier.
Il ne doit pas servir à arrêter une machine automatiquement, à remplacer les procédures de sécurité et de consignation, ni à
évaluer le travail des techniciens. Toute alerte est vérifiée par un humain.

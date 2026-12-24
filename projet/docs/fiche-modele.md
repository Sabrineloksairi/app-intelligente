# Fiche du modèle LivrAI

Version : 1.0.0

| | |
|---|---|
| **Rôle** | Estimer le risque de retard d'une commande avant son expédition |
| **Type** | Gradient boosting (`HistGradientBoostingClassifier`, scikit-learn 1.8.0) |
| **Entrées** | 12 informations connues à la commande, plus le jour, le mois et l'heure |
| **Sortie** | Une probabilité, une action proposée et les trois éléments les plus influents |
| **Données** | DataCo Smart Supply Chain, 180 519 lignes de 2015 à 2018. Entraînement sur 2015 et 2016 |
| **Statut** | **Non promu en production** : C1, C2 et C3 ne sont pas atteints |

## Usage prévu

Aider un planificateur à trier les commandes du jour. Il accepte ou refuse chaque proposition.

**À ne pas faire** : écarter ou pénaliser un client ou une région, prévenir un client sans relecture, utiliser le score sur les commandes d'une autre entreprise sans nouvelle mesure.

## Mesures sur le test (juillet 2017 à janvier 2018, 24 369 lignes)

| Rappel | Précision | F2 | ROC-AUC | Coût | Lignes signalées |
|---|---|---|---|---|---|
| 0,803 | 0,662 | 0,770 | 0,777 | 61 816 € | 67 % |

Le modèle fait mieux que la règle par mode d'envoi (96 963 €), mais « tout signaler » coûte moins cher (43 756 €).

## Seuils

- « Prioriser » : le seuil qui coûte le moins cher sur la validation, à 15 € par retard raté et 4 € par fausse alerte, avec 60 % de lignes signalées au plus.
- « Prévenir le client » : le seuil à partir duquel 85 % des alertes de la validation sont justes.

## Ce qui compte pour le modèle

Baisse du ROC-AUC sur le test quand on mélange un groupe de variables (`python -m livrai.importance`) :

| Groupe | Baisse |
|---|---|
| Mode d'envoi et délai promis | 0,255 |
| Heure | 0,046 |
| Paiement | 0,015 |
| Chacun des sept autres | 0,002 au plus |

Le modèle repose donc surtout sur le mode d'envoi, et la destination ne compte presque pas.

## Limites connues

- En Second Class et en Standard Class, le modèle classe à peine mieux que le hasard (ROC-AUC de 0,55 et 0,53).
- Le rappel est de 0,816 en Europe et de 0,759 en Asie-Pacifique. Les autres marchés ne sont pas dans le test.
- Les données sont anciennes et semblent en partie simulées.
- Entre l'entraînement et le test, les marchés et les produits changent beaucoup : `livrai.drift` signale une dérive.

## Contrôles

- `tests/test_score.py` : le score ne baisse pas de plus de 0,05.
- `tests/test_comportement.py` : un envoi First Class est plus risqué qu'un envoi Standard Class, le numéro de commande ne change rien, une valeur inconnue ne provoque pas d'erreur.
- `python -m livrai.drift` : compare les commandes reçues à celles de l'entraînement.
- Personnes responsables : le planificateur valide chaque action, le responsable logistique valide les seuils et la mise en service.

Détail des mesures : [rapport.md](rapport.md). Choix : [ADR 001](adr/001-modele-et-explication.md).

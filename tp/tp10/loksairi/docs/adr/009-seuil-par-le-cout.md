# ADR 009 : le seuil d'alerte choisi par le coût des erreurs

Date : 24/12/2026 · Auteurs : Sabrine Loksairi

## Contexte
Le chef d'atelier veut moins de pannes imprévues, mais chaque alerte mobilise un technicien. Les deux erreurs n'ont pas le
même prix : une **panne ratée** (faux négatif) coûte environ **10 000 DH** (arrêt de ligne, réparation en urgence), une
**fausse alerte** (faux positif) environ **1 500 DH** (inspection inutile). Le seuil de 0,3 de l'ADR 004 avait été choisi à
l'œil ; il faut un seuil justifié par ces coûts. Coût d'un seuil = FN × 10 000 + FP × 1 500, mesuré sur le jeu de test
(1 000 relevés, 136 pannes), pour les seuils de 0,05 à 0,95 (`python -m maintai.evaluation`).

## Options étudiées
| Option | Seuil | Rappel | Précision | F1 | Alertes / 1 000 relevés | Pannes ratées | Coût / 1 000 relevés |
|---|---|---|---|---|---|---|---|
| 1. Garder le seuil actuel | 0,30 | 0,750 | 0,622 | 0,680 | 164 | 34 | 433 000 DH |
| 2. Meilleur F1 | 0,35 | 0,721 | 0,649 | 0,683 | 151 | 38 | 459 500 DH |
| 3. Le moins cher | 0,15 | 0,875 | 0,500 | 0,636 | 238 | 17 | 348 500 DH |

1. **0,30** : connu de l'équipe, mais 34 pannes ratées pour 1 000 relevés ; 84 500 DH de plus que l'option 3.
2. **0,35 (meilleur F1)** : le meilleur compromis si les deux erreurs coûtaient pareil ; ici c'est le plus cher des trois,
   car le F1 ignore qu'une panne ratée coûte 6,7 fois plus qu'une fausse alerte.
3. **0,15 (le moins cher)** : rate deux fois moins de pannes, au prix de 74 alertes de plus qu'au seuil 0,3, dont une sur
   deux est une fausse alerte.

Le seuil théorique, si les probabilités du modèle étaient parfaitement calibrées, vaut
1 500 / (1 500 + 10 000) = **0,130** : alerter vaut la peine dès que p × 10 000 > (1 − p) × 1 500. Le seuil mesuré (0,15)
en est proche.

## Décision
**Seuil 0,15**, mis par défaut dans `maintai/config.py` (`MAINTAI_THRESHOLD`). C'est le seuil le moins cher pour l'atelier :
348 500 DH pour 1 000 relevés, soit 84 500 DH de moins qu'au seuil 0,3 (−20 %). Il respecte aussi le critère de qualité
minimale du test de comportement : rappel ≥ 0,85 et précision ≥ 0,45.

## Conséquences
- **Pour l'atelier** : environ 238 alertes pour 1 000 relevés au lieu de 164 ; 17 pannes ratées au lieu de 34. Une alerte sur
  deux est une fausse alerte : il faut l'expliquer aux techniciens pour qu'ils ne finissent pas par ignorer les alertes.
- Le seuil dépend des coûts : si le prix d'une panne ou d'une inspection change, relancer
  `python -m maintai.evaluation --cout-panne … --cout-alerte …` et mettre à jour cet ADR.
- Le test `test_qualite_minimale_au_seuil_choisi` rend la CI rouge si un nouvel entraînement fait passer le rappel sous 0,85
  ou la précision sous 0,45 à ce seuil.
- À surveiller : la calibration des probabilités (écart entre 0,130 et 0,15) et la charge réelle des techniciens.

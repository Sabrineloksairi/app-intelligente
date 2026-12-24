# ADR 009 : le seuil d'alerte choisi par le coût des erreurs

Date : 24/12/2026 · Auteurs : Aya Haffari

## Contexte
Le chef d'atelier trouve qu'il y a trop de pannes imprévues. Une panne ratée coûte 10 000 DH et une fausse alerte 1 500 DH : le seuil de 0,3, choisi à l'œil au TP7, ne tient pas compte de cet écart.

## Options étudiées
Mesures sur les 1 000 relevés du jeu de test, dont 136 pannes (`python -m maintai.evaluation`).

| Option | Seuil | Pannes ratées | Fausses alertes | Rappel | Précision | F1 | Coût |
|---|---|---|---|---|---|---|---|
| 1. Garder le seuil actuel | 0,30 | 34 | 62 | 0,750 | 0,622 | 0,680 | 433 000 DH |
| 2. Le meilleur F1 | 0,35 | 38 | 53 | 0,721 | 0,649 | 0,683 | 459 500 DH |
| 3. Le moins cher | 0,15 | 17 | 119 | 0,875 | 0,500 | 0,636 | 348 500 DH |

1. Seuil actuel : rien à changer, mais une panne sur quatre passe inaperçue.
2. Meilleur F1 : le meilleur équilibre entre rappel et précision, mais il compte les deux erreurs comme si elles coûtaient pareil. C'est la plus chère des trois options.
3. Le moins cher : deux fois moins de pannes ratées qu'à 0,30, mais presque deux fois plus de fausses alertes.

## Décision
Nous retenons le seuil **0,15**, le moins cher des 19 seuils essayés (de 0,05 à 0,95). Une panne ratée coûte 6,7 fois plus qu'une fausse alerte : il vaut mieux alerter plus souvent. Le calcul théorique va dans le même sens : 1 500 / (1 500 + 10 000) = 0,13.

## Conséquences
- **Pour l'atelier** : sur 1 000 relevés, 238 alertes au lieu de 164. Les pannes ratées passent de 34 à 17, et le coût baisse de 84 500 DH (environ 20 %).
- **Plus difficile** : une alerte sur deux est fausse. Il faut prévenir les équipes, sinon elles risquent de ne plus regarder les alertes.
- **Limites** : le seuil a été choisi sur le jeu de test, donc le coût mesuré est un peu optimiste. Les données sont synthétiques.
- **À surveiller** : si l'un des deux coûts change, ou si le modèle est réentraîné sur d'autres données, il faut refaire le calcul.

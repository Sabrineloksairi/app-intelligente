# TP0 : MaintAI

**Nom :** Yasser Rais · **Groupe :** G1

## Le problème

MaintAI cherche à anticiper les pannes d'une machine à l'aide de quatre capteurs : température, vibrations, charge et durée de fonctionnement. Une panne non détectée peut immobiliser toute une ligne de production. L'enjeu principal est donc de repérer les pannes, et non d'obtenir la meilleure accuracy possible.

## Résultats sur le jeu de test

| Modèle | Accuracy | Rappel | Précision |
|---|---:|---:|---:|
| Baseline | 0.824 | 0.000 | 0.000 |
| Régression logistique | 0.889 | 0.574 | 0.737 |

## Mon choix, et pourquoi

Parmi les deux modèles testés, je garde la régression logistique. Son accuracy dépasse nettement celle de la baseline, mais surtout elle détecte des pannes : 57,4 % d'entre elles, alors que la baseline n'en trouve aucune. Avec une précision de 0.737, environ une alerte sur quatre reste toutefois injustifiée.

Ce choix n'est pas définitif : en l'état, le modèle ne remplit pas le critère de rappel fixé ci-dessous. La piste la plus directe serait d'abaisser le seuil de décision, en mesurant l'effet de ce réglage sur un jeu de validation séparé.

## Le critère (rappel >= 0,75) est-il atteint ?

Non. La régression logistique plafonne à 0.574 de rappel, soit 0.176 de moins que l'objectif de 0.75. La baseline, avec un rappel nul, en est encore plus loin. Aucun des deux modèles n'est donc acceptable selon ce critère.

## Ce qui reste flou

- On ignore la taille du jeu de test et la proportion de pannes qu'il contient. Si les classes sont déséquilibrées, l'accuracy donne une image trop flatteuse.
- Rien ne garantit que le découpage entraînement / test évite toute fuite d'information.
- Le seuil de décision utilisé n'est pas indiqué. En le baissant, on gagnerait sans doute du rappel, mais on perdrait probablement de la précision.
- Le coût d'une fausse alerte n'a pas été comparé à celui d'une panne manquée.
- Avant un usage réel, il faudrait tester le modèle sur plus de pannes et dans des conditions de fonctionnement plus variées.

---

# Analyse actualisée : MaintAI

**Nom :** Yasser Rais · **Groupe :** G1

## Le problème

L'objectif reste le même : prédire une panne à partir de la température, des vibrations, de la charge et de la durée de fonctionnement. Comme une panne ratée peut arrêter la ligne, c'est le rappel qui sert de métrique principale.

## Résultats sur le jeu de test

| Modèle | Accuracy | Rappel | Précision |
|---|---:|---:|---:|
| Régression logistique | 0.839 | 0.847 | 0.527 |
| Random forest | 0.862 | 0.693 | 0.592 |
| Gradient boosting | 0.888 | 0.608 | 0.713 |
| K plus proches voisins | 0.878 | 0.540 | 0.699 |
| Baseline | 0.824 | 0.000 | 0.000 |

## Mon choix, et pourquoi

Je retiens la régression logistique, qui obtient le rappel le plus élevé (0.847) : c'est elle qui laisse passer le moins de pannes. Le gradient boosting a une meilleure accuracy, mais dans ce contexte le rappel passe avant : rater une panne coûte plus cher que déclencher une alerte pour rien.

En contrepartie, sa précision n'est que de 0.527 : près d'une alerte sur deux sera fausse. Il faudra décider, selon le coût réel d'une intervention, si ce volume de fausses alertes est acceptable ou s'il faut le réduire.

## Le critère (rappel >= 0,75) est-il atteint ?

Oui. Avec 0.847, la régression logistique dépasse l'objectif de 0.097. Ce résultat ne vaut cependant que pour ce jeu de test : il devra être confirmé sur un jeu de validation ou sur de nouvelles données avant toute mise en production.

## Ce qui reste flou

- La taille du jeu de test et le nombre de pannes qu'il contient ne sont toujours pas connus.
- Avec une précision de 0.527, les fausses alertes risquent d'être nombreuses ; leur coût sur le terrain reste à évaluer.
- Le seuil de décision n'est pas précisé ; un autre seuil changerait l'équilibre entre rappel et précision.
- Il faut s'assurer que le découpage aléatoire n'introduit pas de fuite entre entraînement et test.
- Les performances doivent encore être vérifiées sur de vraies pannes et dans d'autres conditions de fonctionnement avant de décider d'un déploiement.

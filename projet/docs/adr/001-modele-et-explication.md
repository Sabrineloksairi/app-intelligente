# ADR 001 – Modèle, explication et limite d'alertes

Date : 23/12/2026 · Statut : proposé, à relire par le groupe

## Contexte

L'étude de conception prévoit LightGBM et SHAP, avec un seuil qui minimise le coût (15 € par retard raté, 4 € par fausse alerte).

## Décisions

1. **`HistGradientBoostingClassifier` (scikit-learn) au lieu de LightGBM.** Même famille d'algorithme, sans bibliothèque de plus dans l'image Docker. C'est aussi le modèle du premier essai.
2. **Explication par remplacement au lieu de SHAP.** Pour chaque groupe de variables (mode d'envoi, destination, produit…), on met à la place les valeurs de 20 commandes de référence et on mesure de combien la probabilité change. Le mode d'envoi et le délai promis restent ensemble, car ils sont liés. Limite : contrairement à SHAP, la somme des effets n'est pas égale à la prédiction.
3. **Au plus 60 % de commandes signalées, sur la validation.** Avec ces coûts, signaler une commande est rentable dès 4 / (15 + 4) = 21 % de risque. Sans limite, le seuil optimal revient donc presque à tout signaler, ce qui n'aide pas le planificateur à trier.
4. **Deux niveaux d'alerte.** Au-dessus du seuil : « prioriser ». Au-dessus d'un second seuil, à partir duquel au moins 85 % des alertes de la validation sont justes : « prévenir le client ». La valeur de 85 % est un choix du groupe, à confirmer.

## Conséquences

- La limite de 60 % est respectée sur la validation ; le taux peut être un peu différent sur le test.
- Si le groupe garde ces choix, les sections 3 et 7 de l'étude de conception sont à mettre à jour.

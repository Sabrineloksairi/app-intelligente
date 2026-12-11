# ADR 007 : découper les documents en morceaux de 150 mots, avec un chevauchement de 30

Date : 10/12/2026 · Auteur : Sabrine Loksairi

## Contexte
La recherche par le sens compare la question à des morceaux de documents, et en séance 11 le LLM lira les 3 morceaux trouvés pour répondre au technicien. La taille des morceaux décide à la fois si la bonne phrase est trouvée, et combien de texte le LLM devra lire.

## Options étudiées
Mesures sur les 17 documents de `corpus/` et les 15 questions de `rag_eval/questions.jsonl`, avec qwen3-embedding:0.6b sur mon portable :

| Taille, chevauchement | Morceaux | Index | hit@1 | hit@3 | Texte lu par le LLM (3 morceaux) |
|---|---|---|---|---|---|
| 30 mots, 10 | 118 | 27 s | 0,53 | 0,80 | environ 90 mots |
| 60 mots, 15 | 55 | 25 s | 0,53 | 0,87 | environ 180 mots |
| 150 mots, 30 | 22 | 20 s | 0,67 | 0,87 | environ 450 mots |

1. **30 mots** : le texte le plus court à lire, mais le moins bon : un morceau perd son contexte (le titre de la notice, le nom de la machine) ; 3 questions sur 15 ne sont même pas dans le top 3.
2. **60 mots** (valeur par défaut) : bon hit@3, mais hit@1 de 0,53 ; la question sur la vidange de la presse est ratée, car la phrase « 4 000 heures » est séparée du titre « presse hydraulique ».
3. **150 mots** : meilleur hit@1 (10/15) et hit@3 égal au meilleur (13/15) ; le titre et la liste d'entretien restent ensemble. Mais un morceau mélange plusieurs sujets : la question sur le fût rouge des chiffons est ratée, noyée dans un grand morceau du manuel.

## Décision
Morceaux de **150 mots avec un chevauchement de 30**. C'est la seule taille qui améliore le hit@1, qui compte le plus pour un technicien pressé (le premier résultat est celui qu'il lit), sans perdre de hit@3. L'index est aussi le plus petit et le plus rapide à construire (22 morceaux, 20 s).

## Conséquences
- **Séance 11** : le LLM lira environ 450 mots (3 × 150) au lieu de 180 : la consigne sera plus longue, la réponse un peu plus lente sur un portable sans carte graphique, et le petit modèle qwen2.5:1.5b devra trouver la bonne phrase dans des morceaux qui parlent de plusieurs choses ; il pourra être distrait par un passage voisin ou citer la mauvaise ligne.
- Une réponse très courte (une phrase du manuel) peut être noyée dans un grand morceau : à surveiller sur les questions ratées (chiffons, courroie du compresseur C1).
- Les écarts reposent sur 15 questions seulement (une question = 0,07 de hit@k) : à remesurer avec plus de questions, et à comparer avec l'ajout du titre dans chaque morceau (exercice 5), qui pourrait permettre de revenir à 60 mots.
- Changer de taille ou de modèle d'embedding impose de reconstruire l'index (`python -m maintai.rag.index --taille 150 --chevauchement 30`).

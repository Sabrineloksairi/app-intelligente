# ADR 007 : taille des morceaux pour la recherche dans les documents

Date : 10/12/2026 · Auteurs : Aya Haffari

## Contexte
MaintAI doit retrouver, parmi 17 documents de maintenance, le passage qui répond à la question d'un technicien. On découpe les documents en morceaux de N mots avant de les transformer en vecteurs. La taille des morceaux est une contrainte forte : trop petits, ils perdent leur contexte ; trop gros, ils mélangent plusieurs sujets. Le critère est le hit@k mesuré sur 15 questions de test (`rag_eval/questions.jsonl`), avec le modèle d'embedding `qwen3-embedding:0.6b`.

## Options étudiées
1. **30 mots (chevauchement 8)** : 111 morceaux. hit@1 = 0,53, hit@3 = 0,73. Les morceaux coupent souvent la phrase de la réponse et ne disent plus de quel document ils viennent.
2. **60 mots (chevauchement 15)** : 55 morceaux. hit@1 = 0,60, hit@3 = 0,87.
3. **150 mots (chevauchement 30)** : 22 morceaux. hit@1 = 0,67, hit@3 = 0,87 ; à 150 mots, une recherche par les mots (sans embedding) atteint même 0,93 en hit@3.
4. **60 mots avec le titre du document au début de chaque morceau** : hit@1 = 0,73, hit@3 = 0,93, pour environ 12 % de texte en plus. À 30 mots, le titre donne 0,67 et 0,93.

Durée de construction de l'index : 105 à 116 s dans tous les cas (elle dépend du texte total, pas du nombre de morceaux).

## Décision
Morceaux de **60 mots avec un chevauchement de 15 mots, et le titre du document au début de chaque morceau** : c'est la configuration qui a obtenu les meilleurs résultats mesurés à la fois pour hit@1 (0,73) et pour hit@3 (0,93). La raison principale est la contrainte du projet : un technicien lit **le premier résultat**, donc hit@1 compte plus que hit@3, et le titre redonne à chaque morceau le sujet que le découpage lui a fait perdre. Je n'ai pas mesuré 150 mots avec titre : cette option reste à tester.

## Conséquences
- **Facilite :** de bons résultats pour des questions avec peu de mots communs avec le document (« bruit de métal » pour la courroie), et un index construit une fois (environ 2 minutes) puis réutilisé.
- **Rend plus difficile :** le titre répété grossit le texte à transformer en vecteurs (+12 %). Dans le code, `construire_index` ne l'ajoute pas encore : il est ajouté seulement dans `exos/ex5.py`, ce qui reste à intégrer.
- **À surveiller :** une question reste ratée dans toutes les tailles (« Le moteur de la presse est brûlant… ») parce que le technicien emploie un mot (« brûlant ») que le document n'emploie pas (« surchauffe ») ; 15 questions est un petit échantillon, donc l'écart entre 0,87 et 0,93 correspond à une seule question ; et le document piégé de l'exercice 7 montre que ce que le corpus contient doit être contrôlé.

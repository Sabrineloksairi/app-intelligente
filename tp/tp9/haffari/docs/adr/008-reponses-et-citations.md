# ADR 008 : réponses, citations et seuil de similarité

Date : 17/12/2026 · Auteurs : Aya Haffari

## Contexte
L'assistant de MaintAI répond à un technicien à partir des documents de l'atelier (18 documents, 23 morceaux de 150 mots, chevauchement 30).
Un LLM de 1,5 milliard de paramètres (`qwen2.5:1.5b`) tourne sur un portable sans carte graphique : 10 à 40 secondes par réponse. Il faut décider
combien de morceaux lui donner (k), à partir de quelle ressemblance un morceau est « trop loin » (le seuil `SCORE_MIN`), comment il cite ses sources,
et ce qui se passe quand rien de pertinent n'est trouvé.

## Options étudiées
Mesures faites sur mon PC. Cosinus du meilleur morceau pour chacune des 20 questions de test (15 dans le corpus, 5 hors corpus) :

| Famille | Plus bas cosinus | Plus haut cosinus |
|---|---|---|
| 15 questions dans le corpus | 0,415 (« mélanger deux graisses ») | 0,733 (« vibration > 15 mm/s ») |
| 5 questions hors corpus | 0,198 (« capitale du Maroc ») | 0,616 (« couple de serrage ») |

Les deux familles se chevauchent : « couple de serrage » (0,616) dépasse 13 des 15 questions du corpus, et « durée de vie d'une batterie » (0,488) en dépasse 4.
**Aucun seuil ne sépare les bonnes questions des mauvaises.**

Seuil : 
1. 0,35 (retenu) : écarte « capitale » (0,198) et « directeur » (0,341), sans perdre aucune question du corpus (la plus basse est à 0,415).
2. 0,45 : écarte aussi « prix du roulement » (0,394), mais perd deux bonnes questions du corpus (0,415 et 0,434).
3. pas de seuil : le LLM est appelé pour chaque question, même « capitale du Maroc » (12 à 40 s au lieu de 3,5 s), avec le risque qu'il invente une réponse.

Nombre de morceaux : k = 3 (retenu) ou k = 1. Avec k = 1, le morceau qui contient la réponse est parfois le deuxième (les mesures du TP8 donnent
un hit@3 supérieur au hit@1) ; avec k = 3, la consigne contient environ 450 mots, ce qui reste raisonnable pour le modèle.

Citations : (a) demander au LLM de citer et le croire, ou (b) un champ `sources` **obligatoire** dans le formulaire, vérifié par le code : une source que
le LLM n'a pas reçue est retirée, les doublons aussi, et une réponse sans aucune source vérifiable devient « Je ne trouve pas ».

## Décision
- **k = 3** et **`SCORE_MIN = 0,35`**, juste sous la plus faible bonne question mesurée (0,415).
- **Citations** : champ `sources: list[str]`, **sans valeur par défaut** (sinon le modèle ne le remplit pas), vérifié par le code (option b). Un refus
  (« Je ne trouve pas la réponse dans les documents. ») ne cite aucun document.
- **Quand rien de pertinent n'est trouvé** (aucun morceau au-dessus du seuil) : l'assistant répond « Je ne trouve pas la réponse dans les documents. »
  **sans appeler le LLM** (3,5 s mesurées au lieu de 12 à 40 s) et sans source.

## Conséquences
- Le seuil écarte seulement les questions sans rapport avec l'atelier. Pour les autres, c'est la règle 2 de la consigne qui doit refuser, et elle échoue parfois :
  « durée de vie d'une batterie » (0,488) a reçu « une charge dure huit heures », une réponse à côté, citée du manuel.
- Une source citée n'est pas une preuve de justesse : « le moteur est brûlant, faut-il l'arrêter ? » a reçu « Non », avec deux sources qui existent, alors que
  `procedure_surchauffe.md` dit d'arrêter au-delà de 85 °C. Les réponses doivent être relues à la main ; le code ne vérifie que l'existence des sources.
- Le seuil dépend du modèle d'embedding : à refaire si l'on change `qwen3-embedding:0.6b` ou le découpage des documents (150 mots, chevauchement 30, comme au TP8).
- Mesure sur 20 questions seulement : un écart d'une question pèse 5 %. Refaire les mesures quand le jeu de test grandit.
- Les réponses sont affichées, jamais exécutées : MaintAI n'agit à partir d'aucune réponse du modèle.

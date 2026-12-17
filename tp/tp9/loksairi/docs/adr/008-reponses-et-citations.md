# ADR 008 : répondre avec 3 morceaux au-dessus d'un cosinus de 0,35, et citer les fichiers vérifiés

Date : 17/12/2026 · Auteur : Sabrine Loksairi

## Contexte
L'assistant de MaintAI répond aux techniciens à partir des documents de l'atelier, et doit toujours dire d'où vient sa réponse. Il faut décider combien de morceaux donner au LLM (k), à partir de quel score un morceau est trop loin de la question (SCORE_MIN), comment citer, et que faire quand rien n'est pertinent ; avec un petit modèle (qwen2.5:1.5b) qui se trompe parfois.

## Options étudiées
1. **k = 1** : consigne courte et réponse plus rapide, mais une seule chance de donner le bon passage (hit@1 = 0,67 au TP8, contre hit@3 = 0,87 avec 150 mots).
2. **k = 3, SCORE_MIN = 0,35** (valeurs du starter) : le bon passage est plus souvent fourni ; environ 450 mots à lire par réponse.
3. **k = 3, SCORE_MIN = 0,45** : écarterait plus de questions hors corpus (la batterie à 0,488 resterait), mais le polycopié a mesuré que 0,45 fait perdre 2 bonnes questions ; mes bonnes questions sont à 0,586 et 0,593, déjà proches.
4. **Pas de seuil** : le LLM est toujours appelé ; il dit parfois « Je ne trouve pas » (couple de serrage, 0,617), mais il coûte 6 à 40 s même pour « la capitale du Maroc ».
5. **Citations** : un nom de fichier, vérifié par le code ; ou une phrase recopiée du document (plus précis, mais le modèle peut l'inventer, et c'est plus difficile à vérifier).

Mesures (sprints 1 et 3, mon portable) :

| Question | Famille | Meilleur cosinus | Résultat |
|---|---|---|---|
| vibration au-delà de 15 mm/s | corpus | 0,735 | juste |
| moteur de la presse brûlant | corpus | 0,593 | **faux mais cité** |
| vidange de la presse hydraulique | corpus | 0,586 | juste |
| couple de serrage presse 3 | hors corpus | 0,617 | Je ne trouve pas (par le LLM) |
| prix du roulement 6205 (technicien) | hors corpus / réservé | 0,621 puis 0,407 après filtre | « 38 dirhams » avant le filtre, Je ne trouve pas après |
| batterie de chariot | hors corpus | 0,488 | répond à côté (charge de 8 h) |
| directeur de l'usine | hors corpus | 0,342 | Je ne trouve pas, LLM non appelé |
| capitale du Maroc | hors corpus | 0,200 | Je ne trouve pas, LLM non appelé |

Sur 5 questions jugées à la main : 2 justes, 2 fausses (dont une citée), 1 fuite d'un document réservé (corrigée par le filtre des rôles). Hors corpus : 3 « Je ne trouve pas » sur 5 (2 par le seuil, 1 par le LLM). Les deux familles se chevauchent : une question hors corpus (0,617) dépasse deux bonnes questions (0,586 ; 0,593).

## Décision
- **k = 3** : on garde le meilleur hit@3 du TP8 ; la réponse prend 6 à 14 s, acceptable pour un technicien.
- **SCORE_MIN = 0,35** : comme les deux familles se chevauchent, aucun seuil ne les sépare ; 0,35 écarte seulement les questions sans rapport avec l'atelier (capitale 0,200, directeur 0,342) sans risquer de bonne question. La règle 2 de la consigne fait le reste (le couple de serrage).
- **Citations** : le champ `sources` du schéma `Reponse` est **obligatoire** ; il contient des noms de fichiers du corpus ; le code ne garde que ceux des morceaux réellement donnés, sans doublon ; une réponse sans source vérifiable, ou une réponse « Je ne trouve pas », est rendue sans source.
- **Rien de pertinent** : si aucun morceau n'atteint 0,35, l'assistant répond exactement « Je ne trouve pas la réponse dans les documents. », sans appeler le LLM (2,5 s) ; idem si la réponse du LLM n'est pas un JSON valide.

## Conséquences
- **Facilite** : chaque réponse affichée a au moins une source qui a vraiment été lue ; les questions hors sujet sont refusées vite et sans coût ; un document réservé n'est jamais lu par le modèle pour un technicien.
- **Ne garantit pas** : qu'une réponse citée soit juste. Mesuré : « Non, le moteur ne doit pas être arrêté », citée avec `procedure_surchauffe.md` qui dit l'inverse ; et la batterie, citée avec le mauvais fichier. L'interface doit montrer les sources pour que le technicien relise la procédure, et une consigne de sécurité ne doit jamais dépendre de l'assistant seul.
- **À surveiller** : les questions « limites » autour de 0,35 (le directeur à 0,342) ; les réponses longues malgré la règle « deux phrases » ; refaire ces mesures avec plus de questions, et si le corpus grandit (le chevauchement des familles pourrait augmenter), ou si l'on change de modèle d'embedding (tous les cosinus changent).

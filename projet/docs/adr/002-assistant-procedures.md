# ADR 002 – Assistant sur les procédures

Date : 23/12/2026 · Statut : accepté par le groupe le 24/12/2026

## Contexte

La conception prévoit un RAG avec ChromaDB, sentence-transformers et Ollama. Le TP9 d'Aya contient déjà un RAG testé, avec numpy et Ollama.

## Décisions

1. **Repartir du TP9.** Le corpus tient en 13 morceaux : une matrice numpy suffit, sans base vectorielle. L'embedding est `qwen3-embedding:0.6b`, servi par Ollama, donc sans bibliothèque de plus dans l'image Docker.
2. **`qwen2.5:3b` au lieu de `qwen2.5:1.5b`.** Sur 28 questions de réglage, le 3b a 25 bonnes réponses et ses 3 erreurs sont des refus. Le 1.5b en a 23 après relecture, avec 3 affirmations fausses (par exemple « 48 heures » au lieu de 12). Un refus est moins grave qu'une procédure fausse. En contrepartie, le 3b est plus lent.
3. **Pas de réponse sans source.** Le code retire les sources que le LLM n'a pas reçues. S'il n'en reste aucune, l'assistant répond qu'il ne trouve pas.
4. **Un second essai après un refus.** Le 3b refusait souvent les questions fermées (« peut-on… ? »). Après un refus, il doit recopier la phrase qui répond, et le code vérifie qu'elle est dans le document. Exiger cette citation dès le premier essai corrigeait les refus, mais faisait échouer 5 des 17 premières questions de réglage.
5. **Questions de réglage et de notation séparées.** Après chaque mesure, les questions passent dans `reglage.jsonl` et la mesure suivante utilise 20 questions nouvelles, écrites avant le réglage.

## Conséquences

- C5 est atteint de justesse : 16/20 après relecture, contre 15/20 avant le second essai. Une source citée prouve que le document a été lu, pas que la phrase est juste.
- L'assistant répond plus souvent, donc aussi à tort : une question hors sujet sur 5 a reçu une réponse.
- Pour progresser : essayer un LLM plus grand sur `reglage.jsonl`, puis noter sur 20 nouvelles questions.

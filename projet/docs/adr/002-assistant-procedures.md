# ADR 002 – Assistant sur les procédures

Date : 23/12/2026 · Statut : proposé, à relire par le groupe

## Contexte

La conception prévoit un RAG avec ChromaDB, sentence-transformers et Ollama. Le TP9 d'Aya contient déjà un RAG testé, avec numpy et Ollama.

## Décisions

1. **Repartir du TP9.** Le corpus tient en 13 morceaux : une matrice numpy suffit, sans base vectorielle. L'embedding est `qwen3-embedding:0.6b`, servi par Ollama, donc sans bibliothèque de plus dans l'image Docker.
2. **`qwen2.5:3b` au lieu de `qwen2.5:1.5b`.** Sur 28 questions de réglage, le 3b a 25 bonnes réponses et ses 3 erreurs sont des refus. Le 1.5b en a 23 après relecture, avec 3 affirmations fausses (par exemple « 48 heures » au lieu de 12). Un refus est moins grave qu'une procédure fausse. En contrepartie, le 3b est plus lent.
3. **Pas de réponse sans source.** Le code retire les sources que le LLM n'a pas reçues. S'il n'en reste aucune, l'assistant répond qu'il ne trouve pas.
4. **Questions de réglage et de notation séparées.** Les 20 questions du premier essai ont servi à choisir le LLM : elles sont passées dans `reglage.jsonl`. C5 est mesuré une seule fois sur 20 nouvelles questions.

## Conséquences

- C5 n'est pas atteint (15/20). Une source citée prouve que le document a été lu, pas que la phrase est juste.
- Pour progresser : régler les consignes sur `reglage.jsonl`, surtout pour les questions fermées (« peut-on… ? »), puis écrire 20 nouvelles questions pour noter.

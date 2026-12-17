"""Le meilleur cosinus de chaque question de test, pour choisir le seuil SCORE_MIN (ADR 008).

Usage (depuis TP/TP9, avec l'index construit) : python rag_eval/cosinus.py
"""
import json
import sys

from maintai.config import ROOT, get_settings
from maintai.rag.answer import SCORE_MIN
from maintai.rag.index import Index, chercher, ollama_embed


def lire(nom: str) -> list[str]:
    with (ROOT / "rag_eval" / nom).open(encoding="utf-8") as f:
        return [json.loads(ligne)["question"] for ligne in f if ligne.strip()]


def meilleurs(index: Index, questions: list[str]) -> list[tuple[float, str, str]]:
    """Pour chaque question : (meilleur cosinus, document du meilleur morceau, question)."""
    resultat = []
    for q in questions:
        meilleur = chercher(q, index, ollama_embed, k=1)[0]
        resultat.append((meilleur["score"], meilleur["source"], q))
    return resultat


def main() -> int:
    index = Index.charger(get_settings().index_dir)
    familles = {"dans le corpus": lire("questions.jsonl"), "hors corpus": lire("hors_corpus.jsonl")}
    for nom, questions in familles.items():
        lignes = sorted(meilleurs(index, questions))
        print(f"===== {nom} ({len(lignes)} questions), du plus bas au plus haut cosinus =====")
        for score, source, q in lignes:
            marque = "  " if score >= SCORE_MIN else "X "      # X : sous le seuil, le LLM n'est pas appelé
            print(f"{marque}{score:.3f}  {source:<32} {q[:60]}")
        print(f"min {lignes[0][0]:.3f} · max {lignes[-1][0]:.3f}\n")
    print(f"Seuil SCORE_MIN = {SCORE_MIN} ; X = question écartée sans appeler le LLM")
    return 0


if __name__ == "__main__":
    sys.exit(main())

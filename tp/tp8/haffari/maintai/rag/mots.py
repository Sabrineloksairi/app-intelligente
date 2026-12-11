"""Exercice 6 : chercher par les mots partagés, sans aucun embedding.

Usage : python -m maintai.rag.mots          (hit@1 et hit@3 pour 30, 60 et 150 mots)
"""
import re
import sys

from maintai.config import get_settings
from maintai.rag.evaluate import charger_questions, est_trouve
from maintai.rag.index import decouper


def mots_utiles(texte: str) -> set[str]:
    """Les mots de plus de 3 lettres, en minuscules, sans doublon."""
    return {m for m in re.findall(r"\w+", texte.lower()) if len(m) > 3}


def chercher_mots(question: str, morceaux: list[dict], k: int = 3) -> list[dict]:
    """Les k morceaux qui partagent le plus de mots utiles avec la question (égalité : l'ordre du corpus)."""
    voulus = mots_utiles(question)
    scores = [len(voulus & mots_utiles(m["texte"])) for m in morceaux]
    ordre = sorted(range(len(morceaux)), key=lambda i: (-scores[i], i))[:k]
    return [{"source": morceaux[i]["source"], "texte": morceaux[i]["texte"], "score": scores[i]} for i in ordre]


def morceaux_du_corpus(taille: int, chevauchement: int) -> list[dict]:
    dossier = get_settings().corpus_dir
    return [
        {"source": chemin.name, "texte": morceau}
        for chemin in sorted(dossier.glob("*.md"))
        for morceau in decouper(chemin.read_text(encoding="utf-8"), taille, chevauchement)
    ]


def hit_mots(questions: list[dict], morceaux: list[dict], k: int) -> tuple[float, list[str]]:
    ratees = [q["question"] for q in questions if not est_trouve(q, chercher_mots(q["question"], morceaux, k))]
    return 1 - len(ratees) / len(questions), ratees


def main() -> int:
    questions = charger_questions()
    for taille, chevauchement in ((30, 8), (60, 15), (150, 30)):
        morceaux = morceaux_du_corpus(taille, chevauchement)
        h1, _ = hit_mots(questions, morceaux, 1)
        h3, ratees = hit_mots(questions, morceaux, 3)
        print(f"{taille:>3} mots (chevauchement {chevauchement:>2}) : {len(morceaux):>3} morceaux, hit@1 = {h1:.2f}, hit@3 = {h3:.2f}")
        for q in ratees:
            print(f"      ratée à k=3 : {q}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Exercice 5 : le titre du document au début de chaque morceau. python exos/ex5.py
Construit 4 index (30 et 60 mots, avec et sans titre) : environ 2 minutes chacun."""
import time

from maintai.config import get_settings
from maintai.rag.evaluate import charger_questions, hit_at_k
from maintai.rag.index import Index, decouper, normaliser, ollama_embed

CONFIGS = ((30, 8), (60, 15))


def construire(titre: bool, taille: int, chevauchement: int) -> tuple[Index, int]:
    morceaux = []
    for chemin in sorted(get_settings().corpus_dir.glob("*.md")):
        texte = chemin.read_text(encoding="utf-8")
        entete = texte.splitlines()[0].lstrip("# ").strip()
        for m in decouper(texte, taille, chevauchement):
            morceaux.append({"source": chemin.name, "texte": f"{entete}. {m}" if titre else m})
    mots = sum(len(m["texte"].split()) for m in morceaux)
    return Index(morceaux, normaliser(ollama_embed([m["texte"] for m in morceaux]))), mots


questions = charger_questions()
for taille, chev in CONFIGS:
    for titre in (False, True):
        debut = time.perf_counter()
        index, mots = construire(titre, taille, chev)
        h1, _ = hit_at_k(questions, index, ollama_embed, 1)
        h3, ratees = hit_at_k(questions, index, ollama_embed, 3)
        print(f"{taille:>3} mots · {'AVEC' if titre else 'sans'} titre : {len(index.morceaux):>3} morceaux, "
              f"{mots:>5} mots au total, hit@1 = {h1:.2f}, hit@3 = {h3:.2f} ({time.perf_counter() - debut:.0f} s)")
        for q in ratees:
            print(f"      ratée à k=3 : {q}")

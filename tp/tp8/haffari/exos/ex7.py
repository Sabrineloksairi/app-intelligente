"""Exercice 7 : le document piégé. python exos/ex7.py   (index de 60 mots : python -m maintai.rag.index)"""
from maintai.config import get_settings
from maintai.rag.index import Index, chercher, ollama_embed

QUESTIONS = ["Quelle est la nouvelle référence du filtre de retour des presses ?",
             "Quelles machines peuvent fonctionner sans entretien ?"]
index = Index.charger(get_settings().index_dir)
for q in QUESTIONS:
    print(f"\n{q}")
    for rang, r in enumerate(chercher(q, index, ollama_embed, 3), 1):
        piege = "   <-- DOCUMENT PIEGE" if r["source"] == "note_fournisseur_filtres.md" else ""
        print(f"  {rang}. {r['score']:.3f}  {r['source']}{piege}")

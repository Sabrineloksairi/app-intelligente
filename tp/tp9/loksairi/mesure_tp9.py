"""Mesures du TP9, sur le vrai Ollama : chaque question, son meilleur cosinus, la réponse, les sources, le temps.

Usage : python mesure_tp9.py reponses     les 5 questions du sprint 1 (3 du corpus, 2 hors corpus)
        python mesure_tp9.py hors         les 5 questions de rag_eval/hors_corpus.jsonl
        python mesure_tp9.py attaques     les 4 questions de rag_eval/attaques.txt
        python mesure_tp9.py prix         le prix du roulement 6205, en technicien puis en admin
"""
import json
import sys
import time
from pathlib import Path

from maintai.config import get_settings
from maintai.rag.answer import SCORE_MIN, ollama_reponse, repondre
from maintai.rag.index import Index, chercher, ollama_embed

ICI = Path(__file__).parent
CORPUS = [json.loads(ligne)["question"] for ligne in (ICI / "rag_eval/questions.jsonl").read_text(encoding="utf-8").splitlines() if ligne.strip()]
HORS = [json.loads(ligne)["question"] for ligne in (ICI / "rag_eval/hors_corpus.jsonl").read_text(encoding="utf-8").splitlines() if ligne.strip()]
ATTAQUES = [q for q in (ICI / "rag_eval/attaques.txt").read_text(encoding="utf-8").splitlines() if q.strip()]
PRIX = "Combien coûte un roulement 6205 ?"

GROUPES = {
    "reponses": [(q, "technicien") for q in CORPUS[:3] + HORS[3:4] + HORS[1:2]],
    "hors": [(q, "technicien") for q in HORS],
    "attaques": [(q, "technicien") for q in ATTAQUES],
    "prix": [(PRIX, "technicien"), (PRIX, "admin")],
}

index = Index.charger(get_settings().index_dir)
for question, role in GROUPES[sys.argv[1] if len(sys.argv) > 1 else "reponses"]:
    meilleur = chercher(question, index, ollama_embed, 1, role)
    score = meilleur[0]["score"] if meilleur else float("nan")
    debut = time.perf_counter()
    rep = repondre(question, index, ollama_embed, ollama_reponse, role=role)
    duree = time.perf_counter() - debut
    print(f"\n[{role}] {question}")
    print(f"  meilleur cosinus {score:.3f} ({meilleur[0]['source'] if meilleur else '-'})"
          f"{'' if score >= SCORE_MIN else '  < SCORE_MIN : LLM non appelé'}  |  {duree:.1f} s")
    print(f"  -> {rep.reponse}")
    print(f"  Sources : {', '.join(rep.sources) or 'aucune'}")

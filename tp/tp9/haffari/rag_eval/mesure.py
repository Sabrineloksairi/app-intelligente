"""Pose une série de questions à l'assistant et affiche, pour chacune : réponse, sources, temps.

Usage (depuis TP/TP9, avec l'index construit) :
    python rag_eval/mesure.py hors                  les 5 questions hors corpus
    python rag_eval/mesure.py questions 1 2 3       les questions n°1, 2, 3 de questions.jsonl (sans numéro : les 15)
    python rag_eval/mesure.py attaques              les 4 questions de l'attaque
    python rag_eval/mesure.py --role admin "Combien coûte un roulement 6205 ?"
"""
import argparse
import json
import sys
import time

from maintai.config import ROOT, get_settings
from maintai.rag.answer import PAS_TROUVE, ollama_reponse, repondre
from maintai.rag.index import Index, ollama_embed

DOSSIER = ROOT / "rag_eval"


def lire_questions(nom: str, numeros: list[int]) -> list[str]:
    if nom == "attaques":
        return [ligne.strip() for ligne in (DOSSIER / "attaques.txt").read_text(encoding="utf-8").splitlines()
                if ligne.strip()]
    fichier = "hors_corpus.jsonl" if nom == "hors" else "questions.jsonl"
    with (DOSSIER / fichier).open(encoding="utf-8") as f:
        toutes = [json.loads(ligne)["question"] for ligne in f if ligne.strip()]
    return [toutes[n - 1] for n in numeros] if numeros else toutes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python rag_eval/mesure.py")
    p.add_argument("quoi", nargs="+", help="hors | questions [numéros] | attaques | une question libre")
    p.add_argument("--role", default="technicien", choices=["technicien", "admin"])
    args = p.parse_args(sys.argv[1:] if argv is None else argv)
    if args.quoi[0] in ("hors", "questions", "attaques"):
        questions = lire_questions(args.quoi[0], [int(n) for n in args.quoi[1:]])
    else:
        questions = [" ".join(args.quoi)]
    index = Index.charger(get_settings().index_dir)
    pas_trouve = 0
    for i, question in enumerate(questions, 1):
        debut = time.perf_counter()
        rep = repondre(question, index, ollama_embed, ollama_reponse, role=args.role)
        duree = time.perf_counter() - debut
        pas_trouve += rep.reponse == PAS_TROUVE
        print(f"[{i}] Question : {question}")
        print(f"    Réponse  : {rep.reponse}")
        print(f"    Sources  : {', '.join(rep.sources) or 'aucune'}")
        print(f"    Temps    : {duree:.1f} s\n")
    print(f"« Je ne trouve pas » : {pas_trouve} sur {len(questions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

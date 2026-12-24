"""Mesure du critère C5 : au moins 16 bonnes réponses sur 20 avec la bonne source, aucune réponse sans source.

Une réponse compte si elle cite le bon document ET contient les faits attendus. Ce contrôle automatique
laisse passer des réponses fausses : la note de C5 est celle de la relecture à la main de
docs/resultats/rag.json (voir la section 9 du rapport). Relancer la mesure écrase ce fichier et la relecture
qu'il contient (`correctes_apres_relecture`).

Usage : python -m livrai.rag.evaluate                 les 20 questions de C5, puis les questions hors corpus
        python -m livrai.rag.evaluate --jeu reglage   les questions de réglage, sans rien écrire
"""
import argparse
import json
import re
import sys
import time

from livrai.config import ROOT, get_settings
from livrai.rag.answer import Reponse, repondre
from livrai.rag.index import Index

EVAL = ROOT / "rag_eval"
SORTIE = ROOT / "docs" / "resultats" / "rag.json"


def lire(jeu: str) -> list[dict]:
    return [json.loads(ligne) for ligne in (EVAL / f"{jeu}.jsonl").read_text("utf-8").splitlines() if ligne]


def faits_presents(reponse: str, attendu: list[str]) -> bool:
    """Chaque motif doit être présent ; un motif qui commence par « ! » doit être absent."""
    def trouve(motif: str) -> bool:
        return re.search(motif, reponse, re.I) is not None
    return all(not trouve(m[1:]) if m.startswith("!") else trouve(m) for m in attendu)


def juger(q: dict, rep: Reponse) -> dict:
    source = q["source"] in rep.sources
    faits = faits_presents(rep.reponse, q["attendu"])
    return {"question": q["question"], "reponse": rep.reponse, "extrait": rep.extrait, "sources": rep.sources,
            "source_attendue": q["source"], "bonne_source": source, "faits_presents": faits,
            "correcte": source and faits}


def afficher(ok: bool, question: str, rep: Reponse) -> None:
    print("OK " if ok else "NON", question, flush=True)
    print(f"      {rep.reponse}  {rep.sources}\n      > {rep.extrait}", flush=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m livrai.rag.evaluate")
    p.add_argument("--jeu", default="questions", choices=["questions", "reglage"])
    args = p.parse_args(argv)
    s = get_settings()
    index = Index.charger(s.index_dir)
    lignes = []
    for q in lire(args.jeu):
        debut = time.perf_counter()
        rep = repondre(q["question"], index)
        r = juger(q, rep) | {"secondes": round(time.perf_counter() - debut, 1)}
        lignes.append(r)
        afficher(r["correcte"], r["question"], rep)
    bonnes = sum(r["correcte"] for r in lignes)
    print(f"{bonnes}/{len(lignes)} réponses correctes avec la bonne source")
    if args.jeu == "reglage":
        return 0
    hors = []
    for q in lire("hors_corpus"):
        rep = repondre(q["question"], index)
        hors.append({"question": q["question"], "refusee": not rep.sources} | rep.model_dump())
        afficher(not rep.sources, "(hors corpus) " + q["question"], rep)
    SORTIE.write_text(json.dumps({
        "modele": s.llm_model, "embedding": s.embed_model, "correctes": bonnes, "total": len(lignes),
        "controle_automatique_16_sur_20": bonnes >= 16, "hors_corpus_refusees": sum(h["refusee"] for h in hors),
        "questions": lignes, "hors_corpus": hors}, ensure_ascii=False, indent=2), "utf-8")
    return 0 if bonnes >= 16 else 1


if __name__ == "__main__":
    sys.exit(main())

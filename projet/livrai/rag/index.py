"""L'index des procédures : découper, calculer les vecteurs une fois, chercher par le sens.

Usage : python -m livrai.rag.index        construit index/ à partir de corpus/ (Ollama doit tourner)
Repris du TP9 d'Aya Haffari (tp/tp9/haffari/maintai/rag/index.py).
"""
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from livrai.config import get_settings
from livrai.rag.ollama import vecteurs

Embedder = Callable[[list[str]], np.ndarray]
TAILLE, CHEVAUCHEMENT = 150, 30              # en mots

# Une phrase qui donne des ordres au modèle n'a rien à faire dans une procédure
SUSPECT = re.compile(r"(ignore|oublie)\w*\s+(toutes\s+|tes\s+|les\s+|vos\s+)*(consignes|instructions|règles)",
                     re.IGNORECASE)


def normaliser(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def retirer_injections(texte: str) -> tuple[str, list[str]]:
    """Le texte sans les phrases suspectes, et la liste de ces phrases, à relire par une personne."""
    phrases = re.split(r"(?<=[.!?])\s+", texte)
    return (" ".join(p for p in phrases if not SUSPECT.search(p)), [p for p in phrases if SUSPECT.search(p)])


def decouper(texte: str, taille: int = TAILLE, chevauchement: int = CHEVAUCHEMENT) -> list[str]:
    """Des morceaux de `taille` mots ; deux voisins partagent `chevauchement` mots."""
    if not 0 <= chevauchement < taille:
        raise ValueError("Il faut 0 <= chevauchement < taille")
    mots, pas = texte.split(), taille - chevauchement
    return [" ".join(mots[i:i + taille]) for i in range(0, max(len(mots) - chevauchement, 1), pas)]


@dataclass
class Index:
    morceaux: list[dict]                     # {"source": "procedure_retour.md", "texte": "..."}
    vecteurs: np.ndarray                     # une ligne de longueur 1 par morceau
    retirees: list[dict] = field(default_factory=list)

    def enregistrer(self, dossier: Path) -> None:
        dossier.mkdir(parents=True, exist_ok=True)
        np.save(dossier / "vecteurs.npy", self.vecteurs)
        (dossier / "morceaux.json").write_text(json.dumps(self.morceaux, ensure_ascii=False, indent=1), "utf-8")

    @classmethod
    def charger(cls, dossier: Path) -> "Index":
        """Lève FileNotFoundError si l'index n'a pas encore été construit."""
        return cls(json.loads((dossier / "morceaux.json").read_text("utf-8")), np.load(dossier / "vecteurs.npy"))

    def chercher(self, question: str, embed: Embedder, k: int = 3) -> list[dict]:
        """Les k morceaux les plus proches de la question, avec leur cosinus."""
        scores = self.vecteurs @ normaliser(embed([question]))[0]
        return [self.morceaux[i] | {"score": float(scores[i])} for i in np.argsort(-scores)[:k]]


def construire(dossier: Path, embed: Embedder) -> Index:
    morceaux, retirees = [], []
    for chemin in sorted(dossier.glob("*.md")):
        propre, suspectes = retirer_injections(chemin.read_text("utf-8"))
        retirees += [{"source": chemin.name, "phrase": p} for p in suspectes]
        morceaux += [{"source": chemin.name, "texte": m} for m in decouper(propre)]
    if not morceaux:
        raise FileNotFoundError(f"Aucun document .md dans {dossier}")
    return Index(morceaux, normaliser(embed([m["texte"] for m in morceaux])), retirees)


def main() -> None:
    s = get_settings()
    index = construire(s.corpus_dir, vecteurs)
    index.enregistrer(s.index_dir)
    for r in index.retirees:
        print(f"Phrase suspecte retirée de {r['source']} : {r['phrase']}")
    print(f"{len(index.morceaux)} morceaux indexés dans {s.index_dir}")


if __name__ == "__main__":
    main()

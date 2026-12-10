"""Petits outils partagés par les scripts des exercices."""
import time
from pathlib import Path

from maintai.config import ROOT

MESSAGES = [m for m in (ROOT / "messages.txt").read_text(encoding="utf-8").splitlines() if m.strip()]


def chronometre(f, *args, **kwargs):
    """Rend (résultat, durée en secondes)."""
    debut = time.perf_counter()
    resultat = f(*args, **kwargs)
    return resultat, time.perf_counter() - debut


def consigne(message: str) -> str:
    return ("Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
            f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}")


__all__ = ["MESSAGES", "chronometre", "consigne", "Path"]

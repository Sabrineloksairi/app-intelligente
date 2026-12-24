"""Surveillance de l'API : compteurs de requêtes, et journaux en JSON sans donnée personnelle.

Le journal des prédictions sert ensuite à détecter une dérive : python -m livrai.drift
"""
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger("livrai")
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)


class Compteurs:
    """Les requêtes depuis le démarrage de l'API, en mémoire : un redémarrage remet tout à zéro."""

    def __init__(self) -> None:
        self.total_ms = 0.0
        self.par_code: dict[int, int] = {}

    def ajouter(self, code: int, ms: float) -> None:
        self.total_ms += ms
        self.par_code[code] = self.par_code.get(code, 0) + 1

    def resume(self) -> dict:
        n = sum(self.par_code.values())
        return {
            "requetes": n,
            "erreurs_serveur": sum(v for code, v in self.par_code.items() if code >= 500),
            "duree_moyenne_ms": round(self.total_ms / n, 1) if n else 0.0,
            "par_code": {str(code): v for code, v in sorted(self.par_code.items())},
        }


def journaliser(chemin: Path, lignes: list[dict]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    heure = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with chemin.open("a", encoding="utf-8") as f:
        for ligne in lignes:
            f.write(json.dumps({"time": heure, **ligne}, ensure_ascii=False, default=str) + "\n")

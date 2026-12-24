"""Journaux de l'API : prédictions et décisions du planificateur, en JSON, sans donnée personnelle."""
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


def journaliser(chemin: Path, lignes: list[dict]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    heure = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with chemin.open("a", encoding="utf-8") as f:
        for ligne in lignes:
            f.write(json.dumps({"time": heure, **ligne}, ensure_ascii=False, default=str) + "\n")

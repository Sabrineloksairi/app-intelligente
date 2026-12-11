"""Exercice 4 : plusieurs symptômes. min_length=1 seul, puis max_length=3. python exos/ex4.py
Un appel qui dépasse 60 s est abandonné et noté TIMEOUT (le modèle ne s'arrête pas)."""
import json
import sys
import time
from pathlib import Path
from typing import Literal

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from commun import MESSAGES, consigne  # noqa: E402
from pydantic import BaseModel, Field, ValidationError  # noqa: E402

from maintai.config import get_settings  # noqa: E402

Symptome = Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
DELAI = 60


class IncidentSans(BaseModel):
    machine: str
    symptomes: list[Symptome] = Field(min_length=1)
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


class IncidentAvec(IncidentSans):
    symptomes: list[Symptome] = Field(min_length=1, max_length=3)


def appeler(texte: str, schema: dict) -> str:
    s = get_settings()
    corps = {"model": s.llm_model, "stream": False, "options": {"temperature": 0}, "format": schema,
             "messages": [{"role": "user", "content": texte}]}
    r = httpx.post(f"{s.llm_url}/api/chat", json=corps, timeout=DELAI)
    r.raise_for_status()
    return r.json()["message"]["content"]


for classe in (IncidentSans, IncidentAvec):
    schema = classe.model_json_schema()
    print(f"\n=== {classe.__name__} · schéma de symptomes : {json.dumps(schema['properties']['symptomes'], ensure_ascii=False)}")
    for i, message in enumerate(MESSAGES, 1):
        texte = consigne(message).replace("symptome,", "symptomes (une liste),")
        debut = time.perf_counter()
        try:
            brut = appeler(texte, schema)
        except httpx.TimeoutException:
            print(f"{i}. TIMEOUT : pas de réponse complète après {DELAI} s")
            continue
        duree = time.perf_counter() - debut
        try:
            ok = classe.model_validate_json(brut)
            print(f"{i}. {json.dumps(ok.model_dump(), ensure_ascii=False)}  ({duree:.1f} s)")
        except ValidationError as e:
            print(f"{i}. INVALIDE ({duree:.1f} s) : {brut[:100]!r} · {e.error_count()} erreur(s)")

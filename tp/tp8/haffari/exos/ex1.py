"""Exercice 1 : les 5 messages, avec le schéma imposé. python exos/ex1.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from commun import MESSAGES, chronometre  # noqa: E402

from maintai.llm import extraire_incident, ollama_incident  # noqa: E402

for i, message in enumerate(MESSAGES, 1):
    incident, duree = chronometre(extraire_incident, message, ollama_incident)
    print(f"{i}. {message}")
    print(f"   -> {json.dumps(incident.model_dump(), ensure_ascii=False)}  ({duree:.1f} s)")

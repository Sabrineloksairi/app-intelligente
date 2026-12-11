"""Exercice 3 : la température. 5 fois le premier message, à 0 puis à 1. python exos/ex3.py"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from commun import MESSAGES, consigne  # noqa: E402

from maintai.config import get_settings  # noqa: E402
from maintai.llm import Incident  # noqa: E402

s = get_settings()
for temperature in (0, 1):
    reponses = []
    for _ in range(5):
        corps = {"model": s.llm_model, "stream": False, "options": {"temperature": temperature},
                 "format": Incident.model_json_schema(),
                 "messages": [{"role": "user", "content": consigne(MESSAGES[0])}]}
        r = httpx.post(f"{s.llm_url}/api/chat", json=corps, timeout=120)
        r.raise_for_status()
        reponses.append(r.json()["message"]["content"])
    print(f"\n--- temperature {temperature} : {len(set(reponses))} réponse(s) différente(s) sur 5 ---")
    for texte in sorted(set(reponses)):
        print(f"  {reponses.count(texte)} x {texte}")

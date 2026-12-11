"""Mesure du sprint 1 : les 5 messages de messages.txt, sans puis avec le schéma imposé.

Usage : python mesure_llm.py
Pour chaque message : le temps de réponse, la réponse brute du LLM, et si Pydantic l'accepte.
"""
import time
from pathlib import Path

from pydantic import ValidationError

from maintai.llm import Incident, extraire_incident, ollama, ollama_incident

MESSAGES = [m for m in Path(__file__).with_name("messages.txt").read_text(encoding="utf-8").splitlines() if m.strip()]
CONSIGNE = ("Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
            "avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n")


def essai(appel, message: str) -> tuple[float, str, bool]:
    debut = time.perf_counter()
    brut = appel(CONSIGNE + message)
    duree = time.perf_counter() - debut
    try:
        Incident.model_validate_json(brut)
        return duree, brut, True
    except ValidationError:
        return duree, brut, False


for titre, appel in [("SANS schéma (ollama seul)", ollama), ("AVEC schéma (ollama_incident)", ollama_incident)]:
    print(f"\n===== {titre} =====")
    valides = 0
    for message in MESSAGES:
        duree, brut, ok = essai(appel, message)
        valides += ok
        print(f"\n{message}\n  {duree:5.1f} s  {'VALIDE' if ok else 'REFUSÉ'}  {' '.join(brut.split())}")
    print(f"\n-> {valides}/{len(MESSAGES)} réponses valides {titre}")

print("\n===== extraire_incident (avec schéma et seconde chance) =====")
for message in MESSAGES:
    debut = time.perf_counter()
    try:
        resultat = extraire_incident(message, ollama_incident).model_dump()
    except ValueError as err:
        resultat = f"ERREUR : {err}"
    print(f"{time.perf_counter() - debut:5.1f} s  {message}\n         {resultat}")

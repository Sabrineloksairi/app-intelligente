"""Exercice 2 : sans schéma imposé, avec et sans nettoyage. python exos/ex2.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from commun import MESSAGES, chronometre, consigne  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from maintai.llm import Incident, nettoyer, ollama  # noqa: E402

bruts_valides = nettoyes_valides = 0
for i, message in enumerate(MESSAGES, 1):
    brut, duree = chronometre(ollama, consigne(message))          # PAS de schéma
    try:
        Incident.model_validate_json(brut)
        v_brut = True
    except ValidationError:
        v_brut = False
    try:
        Incident.model_validate_json(nettoyer(brut))
        v_net = True
    except ValidationError:
        v_net = False
    bruts_valides += v_brut
    nettoyes_valides += v_net
    print(f"{i}. brut valide : {v_brut} · après nettoyage : {v_net} ({duree:.1f} s)")
    print("   réponse :", repr(brut[:150]))
print(f"\nValides sans nettoyage : {bruts_valides}/{len(MESSAGES)} · avec nettoyage : {nettoyes_valides}/{len(MESSAGES)}")

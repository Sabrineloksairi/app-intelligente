"""Un modèle de langage derrière une simple fonction : du message d'un technicien à un incident vérifié.

Usage : python -m maintai.llm "la presse 3 chauffe, 85 °C, et vibre fort depuis ce matin"
"""
import json
import re
import sys
from collections.abc import Callable
from typing import Literal

import httpx
from pydantic import BaseModel, Field, ValidationError

from maintai.config import get_settings

# Un LLM, pour le reste du code : une fonction qui reçoit un texte et rend un texte
LLM = Callable[[str], str]


class Incident(BaseModel):
    """Le formulaire que le LLM doit remplir."""

    machine: str
    symptome: Literal["surchauffe", "vibration", "bruit", "fuite", "arret", "autre"]
    urgence: int = Field(ge=1, le=3)
    temperature_c: float | None = Field(default=None, ge=-20, le=150)


def nettoyer(brut: str) -> str:
    """Enlève les ```json ... ``` dont le modèle entoure parfois son JSON."""
    texte = brut.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", texte, flags=re.DOTALL)
    return m.group(1) if m else texte


def ollama(consigne: str, schema: dict | None = None) -> str:
    """Envoie la consigne au serveur Ollama et rend le texte de sa réponse."""
    s = get_settings()
    corps = {
        "model": s.llm_model,
        "stream": False,                        # la réponse entière, d'un coup
        "options": {"temperature": 0},          # extraction : la même réponse au même message
        "messages": [{"role": "user", "content": consigne}],
    }
    if schema is not None:
        corps["format"] = schema                # le modèle ne peut écrire que ce qui respecte le schéma
    r = httpx.post(f"{s.llm_url}/api/chat", json=corps, timeout=120)
    r.raise_for_status()
    return r.json()["message"]["content"]


def ollama_incident(consigne: str) -> str:
    """L'appel réel utilisé en service : Ollama, avec le formulaire Incident imposé."""
    return ollama(consigne, schema=Incident.model_json_schema())


def extraire_incident(message: str, llm: LLM) -> Incident:
    """Demande au LLM de remplir le formulaire ; vérifie ; renvoie l'erreur une fois ; abandonne."""
    consigne = (
        "Extrais l'incident de ce message de technicien. Réponds uniquement en JSON "
        f"avec les champs machine, symptome, urgence (1 à 3), temperature_c.\n\n{message}"
    )
    erreur = None
    for _ in range(2):                                     # au plus deux essais
        if erreur is None:
            texte = consigne
        else:                                              # 2e essai : on montre l'erreur au modèle
            texte = f"{consigne}\n\nRéponse invalide : {erreur}\nCorrigez-la et répondez uniquement en JSON."
        brut = llm(texte)                                  # 1. envoyer la consigne
        try:
            return Incident.model_validate_json(brut)      # 2. lire ET vérifier
        except ValidationError as e:                       # 3. garder l'erreur pour le 2e essai
            erreur = str(e)
    raise ValueError("Le LLM n'a pas produit de JSON valide")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print('Usage : python -m maintai.llm "message du technicien"')
        return 2
    incident = extraire_incident(" ".join(argv), ollama_incident)
    print(json.dumps(incident.model_dump(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

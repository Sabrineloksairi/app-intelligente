"""Les deux modèles locaux, servis par Ollama : aucune question ne sort de la machine."""
import httpx
import numpy as np

from livrai.config import get_settings


def _appel(chemin: str, corps: dict) -> dict:
    r = httpx.post(get_settings().llm_url + chemin, json=corps, timeout=180)
    r.raise_for_status()
    return r.json()


def vecteurs(textes: list[str]) -> np.ndarray:
    """Un vecteur par texte."""
    rep = _appel("/api/embed", {"model": get_settings().embed_model, "input": textes})
    return np.array(rep["embeddings"], dtype=np.float32)


def generer(consignes: str, demande: str, schema: dict) -> str:
    """La réponse du LLM, contrainte au schéma JSON donné ; température 0 pour pouvoir refaire les mesures."""
    rep = _appel("/api/chat", {
        "model": get_settings().llm_model,
        "stream": False,
        "options": {"temperature": 0, "seed": 42, "num_predict": 400},
        "format": schema,
        "messages": [{"role": "system", "content": consignes}, {"role": "user", "content": demande}],
    })
    return rep["message"]["content"]

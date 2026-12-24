"""Authentification par clé API, dans l'en-tête X-API-Key."""
import secrets

from fastapi import Header, HTTPException

from livrai.config import get_settings


def exiger_cle(x_api_key: str | None = Header(default=None)) -> None:
    attendue = get_settings().api_key
    if attendue is None:
        raise HTTPException(500, "LIVRAI_API_KEY n'est pas configurée sur le serveur")
    # en octets : compare_digest refuse les textes qui ne sont pas en ASCII
    if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), attendue.encode()):
        raise HTTPException(401, "Clé API absente ou invalide")

"""Authentification par clé API, dans l'en-tête X-API-Key, et rôles : planificateur ou admin."""
import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException

from livrai.config import get_settings


def exiger_cle(x_api_key: str | None = Header(default=None)) -> str:
    """Refuse la requête si la clé est absente ou fausse ; sinon rend le rôle de la clé."""
    s = get_settings()
    if s.api_key is None:
        raise HTTPException(500, "LIVRAI_API_KEY n'est pas configurée sur le serveur")
    if x_api_key is not None:
        # en octets : compare_digest refuse les textes qui ne sont pas en ASCII
        recue = x_api_key.encode()
        if s.admin_key is not None and secrets.compare_digest(recue, s.admin_key.encode()):
            return "admin"
        if secrets.compare_digest(recue, s.api_key.encode()):
            return "planificateur"
    raise HTTPException(401, "Clé API absente ou invalide")


Role = Annotated[str, Depends(exiger_cle)]


def exiger_admin(role: Role) -> None:
    if role != "admin":
        raise HTTPException(403, "Réservé à l'administrateur")

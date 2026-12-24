"""API LivrAI. Lancement : uvicorn livrai.api.main:app --reload --env-file .env"""
import time
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from livrai import __version__
from livrai.api.schemas import (
    Commande,
    DecisionIn,
    HealthOut,
    Lot,
    LotOut,
    Prediction,
    QuestionIn,
    ReindexOut,
    en_tableau,
)
from livrai.api.security import Role, exiger_admin, exiger_cle
from livrai.config import get_settings
from livrai.monitoring import Compteurs, journaliser, logger
from livrai.predict import Predictor
from livrai.rag import answer
from livrai.rag.index import Embedder, Index, construire
from livrai.rag.ollama import generer, vecteurs

state: dict = {}
compteurs = Compteurs()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        state["predictor"] = Predictor.load(get_settings())     # une seule fois, au démarrage
    except FileNotFoundError:
        state["predictor"] = None                               # l'API démarre ; /health le signale
    try:
        state["index"] = Index.charger(get_settings().index_dir)
    except FileNotFoundError:
        state["index"] = None                                   # l'assistant est facultatif
    yield
    state.clear()


app = FastAPI(
    title="LivrAI",
    version=__version__,
    description="Risque de retard d'une commande, avant son expédition. Le système recommande, "
                "le planificateur décide. Ne pas utiliser pour écarter un client ou une région.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def journal_requetes(request: Request, call_next):
    debut = time.perf_counter()
    reponse = await call_next(request)
    ms = (time.perf_counter() - debut) * 1000
    compteurs.ajouter(reponse.status_code, ms)
    logger.info("%s %s %d %.1f ms", request.method, request.url.path, reponse.status_code, ms)
    return reponse


def predire(commandes: list[Commande]) -> list[Prediction]:
    predictor = state.get("predictor")
    if predictor is None:
        raise HTTPException(503, "Modèle absent : lancez python -m livrai.train puis redémarrez l'API")
    sorties = [
        Prediction(id_commande=c.id_commande, seuil=predictor.seuil, version_modele=predictor.version, **r)
        for c, r in zip(commandes, predictor.predict(en_tableau(commandes)), strict=True)
    ]
    journaliser(get_settings().predictions_log, [
        c.model_dump() | {"probabilite": p.probabilite, "action": p.action}
        for c, p in zip(commandes, sorties, strict=True)
    ])
    return sorties


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    p = state.get("predictor")
    return HealthOut(status="ok", modele_charge=p is not None,
                     procedures_indexees=state.get("index") is not None, donnees_modele=p.donnees if p else None)


@app.get("/stats")
def stats() -> dict:
    """Compteurs depuis le démarrage : requêtes, erreurs 5xx, durée moyenne."""
    return compteurs.resume()


router = APIRouter(prefix="/v1", dependencies=[Depends(exiger_cle)])


@router.post("/predict", response_model=Prediction)
def predict(commande: Commande) -> Prediction:
    """Une commande isolée (commande urgente, appel client)."""
    return predire([commande])[0]


@router.post("/predict/batch", response_model=LotOut)
def predict_batch(lot: Lot) -> LotOut:
    """Le lot du matin : 500 commandes au maximum."""
    return LotOut(predictions=predire(lot.commandes))


@router.post("/decisions", status_code=201)
def decision(d: DecisionIn) -> dict:
    """Garde la décision du planificateur, pour analyser ensuite les refus."""
    journaliser(get_settings().decisions_log, [d.model_dump()])
    return {"enregistree": True}


# Les modèles passent par des fonctions : les tests les remplacent par des faux
def get_embed() -> Embedder:
    return vecteurs


def get_llm() -> answer.LLM:
    return generer


Embed = Annotated[Embedder, Depends(get_embed)]


@router.post("/question", response_model=answer.Reponse)
def question(q: QuestionIn, role: Role, embed: Embed,
             llm: Annotated[answer.LLM, Depends(get_llm)]) -> answer.Reponse:
    """Bonus : une réponse tirée des procédures que ce rôle peut lire, avec ses sources, ou un refus."""
    if state.get("index") is None:
        raise HTTPException(503, "Pas d'index : lancez python -m livrai.rag.index puis redémarrez l'API")
    try:
        return answer.repondre(q.question, state["index"], embed, llm, role)
    except httpx.HTTPError as e:
        raise HTTPException(503, "Ollama ne répond pas : est-il lancé, avec ses deux modèles ?") from e


@router.post("/reindex", response_model=ReindexOut, dependencies=[Depends(exiger_admin)])
def reindex(embed: Embed) -> ReindexOut:
    """Relit corpus/ et remplace l'index, sans redémarrer l'API. Réservé à l'administrateur."""
    s = get_settings()
    try:
        index = construire(s.corpus_dir, embed)
    except httpx.HTTPError as e:
        raise HTTPException(503, "Ollama ne répond pas : l'ancien index est gardé") from e
    index.enregistrer(s.index_dir)
    state["index"] = index
    return ReindexOut(morceaux=len(index.morceaux), phrases_retirees=index.retirees)


app.include_router(router)

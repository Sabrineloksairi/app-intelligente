"""API LivrAI. Lancement : uvicorn livrai.api.main:app --reload --env-file .env"""
import time
from contextlib import asynccontextmanager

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
    en_tableau,
)
from livrai.api.security import exiger_cle
from livrai.config import get_settings
from livrai.monitoring import journaliser, logger
from livrai.predict import Predictor

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        state["predictor"] = Predictor.load(get_settings())     # une seule fois, au démarrage
    except FileNotFoundError:
        state["predictor"] = None                               # l'API démarre ; /health le signale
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
    return HealthOut(status="ok", modele_charge=p is not None, donnees_modele=p.donnees if p else None)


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


app.include_router(router)

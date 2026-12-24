"""Schémas d'entrée et de sortie, validés par Pydantic. Tout champ inconnu est refusé (422)."""
from datetime import datetime
from typing import Annotated, Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from livrai.config import DATE, MAX_LOT

Texte = Annotated[str, Field(min_length=1, max_length=80)]
Mode = Literal["Standard Class", "Second Class", "First Class", "Same Day"]
Action = Literal["ne rien changer", "prioriser", "prévenir le client"]

# Champ de l'API -> colonne DataCo. Aucune colonne personnelle ni de fuite n'a de champ.
COLONNES = {
    "mode_envoi": "Shipping Mode",
    "delai_promis_jours": "Days for shipment (scheduled)",
    "marche": "Market",
    "region": "Order Region",
    "pays": "Order Country",
    "categorie": "Category Name",
    "departement": "Department Name",
    "segment_client": "Customer Segment",
    "paiement": "Type",
    "quantite": "Order Item Quantity",
    "prix_produit": "Product Price",
    "taux_remise": "Order Item Discount Rate",
    "date_commande": DATE,
}
EXEMPLE = {
    "id_commande": "1001", "mode_envoi": "First Class", "delai_promis_jours": 1, "marche": "Europe",
    "region": "Western Europe", "pays": "Francia", "categorie": "Cleats", "departement": "Apparel",
    "segment_client": "Consumer", "paiement": "DEBIT", "quantite": 2, "prix_produit": 59.99,
    "taux_remise": 0.05, "date_commande": "2018-01-31T08:30:00",
}


class Commande(BaseModel):
    """Une commande, avec seulement ce qui est connu avant l'expédition."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [EXEMPLE]})

    id_commande: str | None = Field(default=None, max_length=40, description="Numéro technique, renvoyé tel quel")
    mode_envoi: Mode
    delai_promis_jours: int = Field(ge=0, le=10)
    marche: Literal["Europe", "LATAM", "Pacific Asia", "USCA", "Africa"]
    region: Texte
    pays: Texte
    categorie: Texte
    departement: Texte
    segment_client: Literal["Consumer", "Corporate", "Home Office"]
    paiement: Literal["DEBIT", "TRANSFER", "PAYMENT", "CASH"]
    quantite: int = Field(ge=1, le=1000)
    prix_produit: float = Field(ge=0, le=100_000)
    taux_remise: float = Field(ge=0, le=1)
    date_commande: datetime


class Lot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commandes: list[Commande] = Field(min_length=1, max_length=MAX_LOT)


class Facteur(BaseModel):
    variable: str
    effet: float = Field(description="Points de probabilité ajoutés (+) ou retirés (-)")


class Prediction(BaseModel):
    id_commande: str | None
    probabilite: float = Field(description="Probabilité de retard, entre 0 et 1")
    alerte: bool
    action: Action
    facteurs: list[Facteur] = Field(description="Les trois éléments les plus influents")
    seuil: float
    version_modele: str


class LotOut(BaseModel):
    predictions: list[Prediction]


class DecisionIn(BaseModel):
    """Ce que le planificateur a décidé : il accepte ou refuse l'action proposée."""

    model_config = ConfigDict(extra="forbid")
    id_commande: str = Field(min_length=1, max_length=40)
    action_proposee: Action
    probabilite: float = Field(ge=0, le=1)
    decision: Literal["acceptée", "refusée"]


class QuestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500, description="Une question sur les procédures logistiques")


class HealthOut(BaseModel):
    status: str
    modele_charge: bool
    procedures_indexees: bool = Field(description="L'assistant (bonus) a son index")
    donnees_modele: str | None = Field(description="Les données d'entraînement (démonstration ou DataCo)")


class ReindexOut(BaseModel):
    morceaux: int
    phrases_retirees: list[dict] = Field(description="Phrases suspectes retirées des documents, à relire")


def en_tableau(commandes: list[Commande]) -> pd.DataFrame:
    """Les commandes de l'API, sous les noms de colonnes du modèle."""
    df = pd.DataFrame([c.model_dump(include=set(COLONNES)) for c in commandes])
    # L'heure locale de la commande, comme dans DataCo : un éventuel fuseau est ignoré
    df["date_commande"] = [c.date_commande.replace(tzinfo=None) for c in commandes]
    return df.rename(columns=COLONNES)

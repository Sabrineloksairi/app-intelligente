"""Chargement du modèle, prédiction, action proposée et variables les plus influentes."""
import json
from dataclasses import dataclass

import joblib
import numpy as np
import pandas as pd

from livrai.config import FEATURES, Settings
from livrai.data import ajouter_variables

RIEN, PRIORISER, PREVENIR = "ne rien changer", "prioriser", "prévenir le client"

# Le délai promis dépend du mode d'envoi : on les explique ensemble, sinon on testerait
# des commandes impossibles (« Same Day » en 4 jours)
GROUPES = {
    "mode d'envoi": ["Shipping Mode", "Days for shipment (scheduled)"],
    "destination": ["Market", "Order Region", "Order Country"],
    "produit": ["Category Name", "Department Name", "Product Price"],
    "segment client": ["Customer Segment"],
    "paiement": ["Type"],
    "quantité": ["Order Item Quantity"],
    "remise": ["Order Item Discount Rate"],
    "jour de la semaine": ["jour_semaine"],
    "mois": ["mois"],
    "heure": ["heure"],
}


@dataclass
class Predictor:
    modele: object
    reference: pd.DataFrame
    seuil: float
    seuil_prevenir: float | None
    version: str
    donnees: str

    @classmethod
    def load(cls, s: Settings) -> "Predictor":
        """Lève FileNotFoundError si le modèle n'a pas encore été entraîné."""
        paquet = joblib.load(s.model_path)
        info = json.loads(s.info_path.read_text(encoding="utf-8"))
        return cls(paquet["modele"], paquet["reference"], info["seuil"], info["seuil_prevenir"],
                   info["entraine_le"], info["donnees"])

    def _proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.modele.predict_proba(X[FEATURES])[:, 1]

    def action(self, proba: float) -> str:
        if proba < self.seuil:
            return RIEN
        if self.seuil_prevenir is not None and proba >= self.seuil_prevenir:
            return PREVENIR
        return PRIORISER

    def effets(self, X: pd.DataFrame, proba: np.ndarray) -> pd.DataFrame:
        """L'effet de chaque groupe de variables sur la probabilité, une ligne par commande.

        On remplace le groupe par celui de commandes de référence de l'entraînement ; l'effet est
        la probabilité obtenue moins la moyenne des probabilités ainsi modifiées.
        """
        n, r = len(X), len(self.reference)
        repete = X.loc[X.index.repeat(r)].reset_index(drop=True)
        ref = pd.concat([self.reference] * n, ignore_index=True)
        blocs = []
        for colonnes in GROUPES.values():
            bloc = repete.copy()
            bloc[colonnes] = ref[colonnes]
            blocs.append(bloc)
        p = self._proba(pd.concat(blocs, ignore_index=True)).reshape(len(GROUPES), n, r).mean(axis=2)
        return pd.DataFrame(proba[:, None] - p.T, columns=list(GROUPES))

    def predict(self, brutes: pd.DataFrame) -> list[dict]:
        """`brutes` : une ligne par commande, avec les colonnes DataCo connues à la commande."""
        X = ajouter_variables(brutes).reset_index(drop=True)
        proba = self._proba(X)
        effets = self.effets(X, proba)
        sorties = []
        for i, p in enumerate(proba):
            top = effets.iloc[i].sort_values(key=np.abs, ascending=False).head(3)
            sorties.append({
                "probabilite": round(float(p), 4),
                "alerte": bool(p >= self.seuil),
                "action": self.action(float(p)),
                "facteurs": [{"variable": v, "effet": round(float(e), 4)} for v, e in top.items()],
            })
        return sorties

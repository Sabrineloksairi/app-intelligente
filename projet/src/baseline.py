"""Baselines du projet LivrAI (sujet 7 : prédiction de retard de livraison).

Calcule les deux baselines de la section 5 de l'étude de conception
sur l'ensemble de test chronologique (commandes à partir du 01/07/2017).

Usage (depuis le dossier projet/) :
    python src/baseline.py
"""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data" / "DataCoSupplyChainDataset.csv"
COUT_FN, COUT_FP = 15, 4  # euros, voir section 2
TARGET = "Late_delivery_risk"


def metriques(y: pd.Series, p: pd.Series) -> dict:
    tp = int(((y == 1) & (p == 1)).sum())
    fn = int(((y == 1) & (p == 0)).sum())
    fp = int(((y == 0) & (p == 1)).sum())
    rappel = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    f2 = 5 * precision * rappel / (4 * precision + rappel) if precision + rappel else 0.0
    return {
        "rappel": round(rappel, 3),
        "precision": round(precision, 3),
        "F2": round(f2, 3),
        "FN": fn,
        "FP": fp,
        "cout_eur": COUT_FN * fn + COUT_FP * fp,
        "taux_signale": round(float(p.mean()), 3),
    }


def main() -> None:
    df = pd.read_csv(DATA, encoding="latin-1")
    dates = pd.to_datetime(df["order date (DateOrders)"])
    train = df[dates < "2017-01-01"]
    test = df[dates >= "2017-07-01"]
    y = test[TARGET]

    # B1 : majorité par mode d'envoi (apprise sur l'entraînement)
    taux = train.groupby("Shipping Mode")[TARGET].mean()
    regle = (taux > 0.5).astype(int)
    p_b1 = test["Shipping Mode"].map(regle).fillna(1).astype(int)

    # B2 : tout est en retard
    p_b2 = pd.Series(1, index=test.index)

    print(f"Test : {len(test)} commandes, {y.mean():.1%} en retard")
    print("Taux de retard par mode (entraînement) :")
    print(taux.round(3).to_string())
    print("B1 majorité par mode :", metriques(y, p_b1))
    print("B2 tout en retard   :", metriques(y, p_b2))


if __name__ == "__main__":
    main()

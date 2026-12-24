"""Ce qui compte pour le modèle en général : la baisse du ROC-AUC quand on mélange un groupe de variables.

Les groupes sont ceux de l'explication d'une commande (livrai.predict) : le mode d'envoi et le délai
promis sont mélangés ensemble, car l'un se déduit de l'autre.

Usage : python -m livrai.importance        sur la partie test du vrai CSV
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from livrai.config import FEATURES, SEED, TARGET, get_settings
from livrai.data import charger, decouper
from livrai.predict import GROUPES, Predictor

REPETITIONS = 5


def importances(modele, df: pd.DataFrame, repetitions: int = REPETITIONS) -> dict[str, float]:
    """Pour chaque groupe, la baisse moyenne du ROC-AUC, du plus important au moins important."""
    rng = np.random.default_rng(SEED)

    def auc(X: pd.DataFrame) -> float:
        return roc_auc_score(df[TARGET], modele.predict_proba(X)[:, 1])

    X = df[FEATURES]
    depart, baisses = auc(X), {}
    for nom, colonnes in GROUPES.items():
        pertes = []
        for _ in range(repetitions):
            melange = X.copy()
            melange[colonnes] = X[colonnes].iloc[rng.permutation(len(X))].set_axis(X.index)
            pertes.append(depart - auc(melange))
        baisses[nom] = float(np.mean(pertes))
    return dict(sorted(baisses.items(), key=lambda b: -b[1]))


def main() -> None:
    s = get_settings()
    predictor = Predictor.load(s)
    for nom, baisse in importances(predictor.modele, decouper(charger(s.data_path)).test).items():
        print(f"{nom:<20} {baisse:+.3f}")


if __name__ == "__main__":
    main()

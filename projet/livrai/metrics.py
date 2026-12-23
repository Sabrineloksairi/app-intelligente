"""Mesures métier : coût, F2, choix du seuil, baselines et critères d'acceptation."""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from livrai.config import COUT_FN, COUT_FP, TARGET, TAUX_ALERTE_MAX


def mesurer(y, alerte, proba=None) -> dict:
    """Toutes les mesures d'une série d'alertes (0/1) ; le ROC-AUC seulement si les probabilités sont données."""
    y, alerte = np.asarray(y).astype(int), np.asarray(alerte).astype(int)
    tp = int(((y == 1) & (alerte == 1)).sum())
    fn = int(((y == 1) & (alerte == 0)).sum())
    fp = int(((y == 0) & (alerte == 1)).sum())
    f2 = 5 * tp / (5 * tp + 4 * fn + fp) if tp else 0.0
    m = {
        "rappel": tp / (tp + fn) if tp + fn else 0.0,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "f2": f2,
        "fn": fn,
        "fp": fp,
        "cout_eur": COUT_FN * fn + COUT_FP * fp,
        "taux_alerte": float(alerte.mean()),
    }
    if proba is not None:
        m["roc_auc"] = float(roc_auc_score(y, proba))
    return m


def choisir_seuil(y, proba, taux_max: float = TAUX_ALERTE_MAX) -> float:
    """Le seuil qui coûte le moins cher, sans signaler plus de `taux_max` des commandes.

    À appeler sur la VALIDATION, jamais sur le test. Sans la limite, le coût minimal
    revient presque à tout signaler (un retard raté coûte 15 €, une fausse alerte 4 €).
    """
    y, proba = np.asarray(y).astype(int), np.asarray(proba, dtype=float)
    ordre = np.argsort(-proba, kind="stable")
    p, vrais = proba[ordre], np.cumsum(y[ordre])
    n = np.arange(1, len(p) + 1)
    cout = COUT_FN * (y.sum() - vrais) + COUT_FP * (n - vrais)
    fin_de_groupe = np.append(p[1:] != p[:-1], True)     # des probabilités égales sont signalées ensemble
    possibles = np.flatnonzero(fin_de_groupe & (n <= taux_max * len(p)))
    if len(possibles) == 0 or cout[possibles].min() >= COUT_FN * y.sum():
        return float(np.nextafter(p[0], np.inf))         # ne rien signaler coûte moins cher
    return float(p[possibles[np.argmin(cout[possibles])]])


def seuil_de_precision(y, proba, cible: float) -> float | None:
    """Le plus petit seuil dont les alertes sont justes au moins `cible` fois ; None s'il n'existe pas."""
    y, proba = np.asarray(y).astype(int), np.asarray(proba, dtype=float)
    ordre = np.argsort(-proba, kind="stable")
    p = proba[ordre]
    precision = np.cumsum(y[ordre]) / np.arange(1, len(p) + 1)
    bons = np.flatnonzero(np.append(p[1:] != p[:-1], True) & (precision >= cible))
    return float(p[bons[-1]]) if len(bons) else None


def baselines(train: pd.DataFrame, test: pd.DataFrame) -> dict:
    """B1 : classe majoritaire par mode d'envoi, apprise sur l'entraînement. B2 : tout est en retard."""
    regle = (train.groupby("Shipping Mode")[TARGET].mean() > 0.5).astype(int)
    b1 = test["Shipping Mode"].map(regle).fillna(1).astype(int)
    return {
        "B1_mode_envoi": mesurer(test[TARGET], b1),
        "B2_tout_signaler": mesurer(test[TARGET], np.ones(len(test), dtype=int)),
    }


def criteres(modele: dict, base: dict) -> dict:
    """Les critères C1 à C3, dans les deux versions qui existent aujourd'hui.

    « conception » : projet/docs/etude-de-conception.md, section 5 (la version fusionnée dans main).
    « passation »  : le document de passation du 23/12/2026, plus strict sur C1 et C3.
    """
    b1, b2 = base["B1_mode_envoi"], base["B2_tout_signaler"]
    c2 = modele["rappel"] >= 0.80 and modele["precision"] >= 0.70
    return {
        "conception": {
            "C1_f2_b1_plus_0.05": modele["f2"] >= b1["f2"] + 0.05,
            "C2_rappel_0.80_precision_0.70": c2,
            "C3_cout_85pct_b1": modele["cout_eur"] <= 0.85 * b1["cout_eur"],
        },
        "passation": {
            "C1_cout_sous_b2_et_60pct_alertes": (
                modele["cout_eur"] < b2["cout_eur"] and modele["taux_alerte"] <= TAUX_ALERTE_MAX
            ),
            "C2_rappel_0.80_precision_0.70": c2,
            "C3_roc_auc_0.80": modele["roc_auc"] >= 0.80,
        },
    }

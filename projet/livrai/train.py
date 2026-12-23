"""Entraîne un modèle, le compare aux baselines, vérifie C1 à C3 et sauvegarde les artefacts.

Usage : python -m livrai.train                     gradient boosting, vrai CSV
        python -m livrai.train --modele logreg     régression logistique
        python -m livrai.train --demo              données inventées (python -m livrai.demo d'abord)
"""
import argparse
import json
import sys
from datetime import UTC, datetime

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from livrai.config import (
    CATEGORIELLES,
    FEATURES,
    NUMERIQUES,
    PRECISION_PREVENIR,
    SEED,
    TARGET,
    TEMPORELLES,
    Settings,
    get_settings,
)
from livrai.data import charger, decouper
from livrai.demo import DEMO_CSV
from livrai.metrics import baselines, choisir_seuil, criteres, mesurer, seuil_de_precision
from livrai.tracking import enregistrer_run, md5

TAILLE_REFERENCE = 20                # commandes d'entraînement gardées pour expliquer les prédictions


def construire(genre: str, learning_rate: float = 0.05, max_iter: int = 300) -> Pipeline:
    """Le prétraitement fait partie du modèle : une catégorie jamais vue ne fait pas planter la prédiction."""
    nombres = NUMERIQUES + TEMPORELLES
    if genre == "logreg":
        prep = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=20), CATEGORIELLES),
            ("num", StandardScaler(), nombres),
        ])
        return Pipeline([("prep", prep), ("clf", LogisticRegression(max_iter=2000))])
    prep = ColumnTransformer([
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=np.nan), CATEGORIELLES),
        ("num", "passthrough", nombres),
    ])
    clf = HistGradientBoostingClassifier(
        learning_rate=learning_rate, max_iter=max_iter, early_stopping=False,
        categorical_features=list(range(len(CATEGORIELLES))), random_state=SEED,
    )
    return Pipeline([("prep", prep), ("clf", clf)])


def par_marche(test: pd.DataFrame, alerte: np.ndarray) -> dict:
    """Rappel et taux d'alerte par marché : un marché moins bien prévenu se verrait ici (section 8)."""
    t = test[["Market", TARGET]].assign(alerte=alerte)
    return {
        marche: {"n": len(g), "rappel": float(g.loc[g[TARGET] == 1, "alerte"].mean()),
                 "taux_alerte": float(g["alerte"].mean())}
        for marche, g in t.groupby("Market") if g[TARGET].any()
    }


def arrondir(x):
    if isinstance(x, dict):
        return {k: arrondir(v) for k, v in x.items()}
    return round(x, 4) if isinstance(x, float) else x


def sauvegarder(s: Settings, modele, reference: pd.DataFrame, info: dict, metriques: dict) -> None:
    s.models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"modele": modele, "reference": reference}, s.model_path)
    s.info_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    s.metrics_path.write_text(json.dumps(metriques, indent=2, ensure_ascii=False), encoding="utf-8")


def main(argv: list[str] | None = None) -> dict:
    p = argparse.ArgumentParser(prog="python -m livrai.train")
    p.add_argument("--modele", choices=["boosting", "logreg"], default="boosting")
    p.add_argument("--learning-rate", type=float, default=0.05)
    p.add_argument("--max-iter", type=int, default=300)
    p.add_argument("--demo", action="store_true", help="entraîne sur les données inventées de livrai.demo")
    args = p.parse_args(argv or [])
    s = get_settings()
    chemin = DEMO_CSV if args.demo else s.data_path
    if not chemin.exists():
        aide = "lancez python -m livrai.demo" if args.demo else "voir « Données » dans le README"
        raise SystemExit(f"{chemin} est absent : {aide}")

    train, val, test = decouper(charger(chemin))
    modele = construire(args.modele, args.learning_rate, args.max_iter).fit(train[FEATURES], train[TARGET])

    # Les seuils viennent de la validation ; le test ne sert qu'à la mesure finale
    p_val = modele.predict_proba(val[FEATURES])[:, 1]
    seuil = choisir_seuil(val[TARGET], p_val)
    prevenir = seuil_de_precision(val[TARGET], p_val, PRECISION_PREVENIR)
    prevenir = None if prevenir is None else max(prevenir, seuil)

    p_test = modele.predict_proba(test[FEATURES])[:, 1]
    alerte = (p_test >= seuil).astype(int)
    resultat = mesurer(test[TARGET], alerte, p_test)
    base = baselines(train, test)
    crit = criteres(resultat, base)
    empreinte = md5(chemin)
    metriques = arrondir({
        "donnees": "INVENTÉES (démonstration)" if args.demo else chemin.name,
        "n": {"train": len(train), "validation": len(val), "test": len(test)},
        "taux_retard_test": float(test[TARGET].mean()),
        "validation": mesurer(val[TARGET], p_val >= seuil, p_val),
        "test": resultat,
        **base,
        "criteres": crit,
        "par_marche": par_marche(test, alerte),
    })
    # La conception fusionnée fait foi ; un modèle de démonstration n'est jamais promu
    promouvoir = not args.demo and all(crit["conception"].values())
    info = {
        "modele": args.modele,
        "features": FEATURES,
        "seuil": seuil,
        "seuil_prevenir": prevenir,
        "entraine_le": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "donnees": metriques["donnees"],
        "data_md5": empreinte,
        "sklearn_version": sklearn.__version__,
        "promu": promouvoir,
    }
    sauvegarder(s, modele, train[FEATURES].sample(TAILLE_REFERENCE, random_state=SEED), info, metriques)

    params = {"modele": args.modele, "seuil": seuil, "donnees": info["donnees"], "n_train": len(train)}
    if args.modele == "boosting":
        params |= {"learning_rate": args.learning_rate, "max_iter": args.max_iter}
    run_id = enregistrer_run(
        params,
        {f"test_{k}": v for k, v in resultat.items()}
        | {"b1_cout_eur": base["B1_mode_envoi"]["cout_eur"], "b2_cout_eur": base["B2_tout_signaler"]["cout_eur"]},
        modele, train[FEATURES].head(3), empreinte, promouvoir,
    )
    print(json.dumps(metriques, indent=2, ensure_ascii=False))
    print(f"Modèle : {s.model_path} · seuil {seuil:.3f} · promu : {promouvoir} · run MLflow {run_id}")
    return metriques


if __name__ == "__main__":
    main(sys.argv[1:])

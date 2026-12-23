"""Essais d'amélioration du modèle et analyse de ses limites (rapport, sections 5 et 6).

Les variantes sont comparées sur la VALIDATION. Le test ne sert qu'à décrire le modèle déjà retenu.

Usage (depuis projet/, après python -m livrai.train) : python src/essais_modele.py
Écrit docs/resultats/essais.json et docs/resultats/rappel_precision.png (environ une minute).
"""
import json

import joblib
import matplotlib
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_auc_score

from livrai.config import DATE, DEBUT_TEST, FEATURES, ID, ROOT, TARGET, get_settings
from livrai.data import charger, decouper
from livrai.metrics import baselines, choisir_seuil, mesurer
from livrai.train import arrondir, construire

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SORTIE = ROOT / "docs" / "resultats"
MODE = "Shipping Mode"


def enrichir(df: pd.DataFrame) -> pd.DataFrame:
    """Des variables connues à la commande : taille de la commande et taux de retard passés."""
    df = df.copy()
    df["nb_lignes"] = df.groupby(ID)[TARGET].transform("size")
    df["quantite_totale"] = df.groupby(ID)["Order Item Quantity"].transform("sum")
    mois = df[DATE].dt.to_period("M")
    for nom, colonne in [("retard_passe_pays", "Order Country"), ("retard_passe_region", "Order Region")]:
        # Pour chaque ligne, seulement les commandes des mois strictement précédents
        cle = df[colonne] + "|" + df[MODE]
        table = df.groupby([cle, mois])[TARGET].agg(["sum", "size"]).unstack(fill_value=0)
        retards = table["sum"].cumsum(axis=1).shift(1, axis=1, fill_value=0)
        total = table["size"].cumsum(axis=1).shift(1, axis=1, fill_value=0)
        taux = ((retards + 0.55 * 50) / (total + 50)).stack()
        df[nom] = taux.reindex(pd.MultiIndex.from_arrays([cle, mois])).to_numpy()
    return df


def variante(train, val, ajouts=(), **reglages) -> dict:
    m = construire("boosting")
    m.set_params(**{f"clf__{k}": v for k, v in reglages.items()})
    if ajouts:
        etapes = m.named_steps["prep"].transformers
        m.named_steps["prep"].transformers = [etapes[0], (etapes[1][0], etapes[1][1], etapes[1][2] + list(ajouts))]
    colonnes = FEATURES + list(ajouts)
    p = m.fit(train[colonnes], train[TARGET]).predict_proba(val[colonnes])[:, 1]
    precision, rappel, _ = precision_recall_curve(val[TARGET], p)
    return mesurer(val[TARGET], p >= choisir_seuil(val[TARGET], p), p) | {
        "precision_a_rappel_0.80": float(precision[rappel >= 0.80].max())}


def groupe(df: pd.DataFrame) -> pd.Series:
    """Le mode d'envoi, avec matin / après-midi pour Same Day."""
    moment = np.where(df["heure"] < 12, " (avant midi)", " (après midi)")
    return df[MODE] + np.where(df[MODE] == "Same Day", moment, "")


def repere(train, test) -> dict:
    """La précision attendue si, dans un même groupe, les retards sont imprévisibles.

    On signale d'abord les groupes les plus à risque, puis une part tirée au hasard de Standard Class.
    """
    ordre = train.groupby(groupe(train))[TARGET].mean().sort_values(ascending=False).index
    g = test.groupby(groupe(test))[TARGET].agg(["size", "sum"]).reindex(ordre)
    n, vrais, total = 0.0, 0.0, g["sum"].sum()
    for nom, (taille, retards) in g.iterrows():
        part = min(1.0, (0.80 * total - vrais) / retards) if retards else 1.0
        n, vrais = n + part * taille, vrais + part * retards
        if vrais >= 0.80 * total - 1e-6:
            return {"precision_a_rappel_0.80": float(vrais / n), "taux_alerte": float(n / len(test)),
                    "dernier_groupe": nom}
    raise ValueError("rappel de 0,80 jamais atteint")


def figure(test, p, resultat, base) -> None:
    precision, rappel, _ = precision_recall_curve(test[TARGET], p)
    encre, gris = "#191919", "#666666"
    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=200)
    ax.fill_between([0.80, 1.0], 0.70, 1.0, color="#efefef", lw=0)
    ax.text(0.90, 0.93, "zone demandée\npar C2", ha="center", va="center", color=gris, fontsize=9)
    garde = rappel > 0.05
    ax.plot(rappel[garde], precision[garde], color="#257de0", lw=2, solid_capstyle="round")
    points = [("modèle au seuil retenu", resultat, "o", (-8, -16), "right"),
              ("B1 : règle par mode", base["B1_mode_envoi"], "s", (-10, -14), "right"),
              ("B2 : tout signaler", base["B2_tout_signaler"], "D", (-10, -4), "right")]
    for nom, m, forme, decalage, cote in points:
        ax.plot(m["rappel"], m["precision"], forme, ms=8, color="#257de0" if forme == "o" else gris,
                mec="white", mew=1.5, zorder=3, clip_on=False)
        ax.annotate(nom, (m["rappel"], m["precision"]), xytext=decalage, textcoords="offset points",
                    ha=cote, color=encre, fontsize=9)
    ax.set(xlim=(0, 1), ylim=(0.5, 1), xlabel="Rappel (retards trouvés)", ylabel="Précision (alertes justes)")
    ax.set_title("Aucun seuil n'atteint à la fois 0,80 de rappel et 0,70 de précision (test)",
                 loc="left", fontsize=10.5, color=encre)
    ax.grid(color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=gris, length=0)
    fig.tight_layout()
    fig.savefig(SORTIE / "rappel_precision.png")


def main() -> None:
    s = get_settings()
    SORTIE.mkdir(parents=True, exist_ok=True)
    df = charger(s.data_path)
    avant_test = df[DATE] < DEBUT_TEST                   # les variantes ne voient jamais le test
    d = decouper(pd.concat([enrichir(df[avant_test]), df[~avant_test]]))
    prudent = {"max_leaf_nodes": 6, "max_iter": 150, "min_samples_leaf": 200, "l2_regularization": 10}
    commande, passe = ["nb_lignes", "quantite_totale"], ["retard_passe_pays", "retard_passe_region"]
    variantes = {
        "modèle retenu": variante(d.train, d.validation),
        "arbres plus simples": variante(d.train, d.validation, **prudent),
        "arbres plus profonds": variante(d.train, d.validation, max_leaf_nodes=127, max_iter=400),
        "+ taille de la commande": variante(d.train, d.validation, commande),
        "+ retards passés par pays et région": variante(d.train, d.validation, passe),
        "+ toutes ces variables": variante(d.train, d.validation, commande + passe),
    }

    modele = joblib.load(s.model_path)["modele"]
    p = {nom: modele.predict_proba(part[FEATURES])[:, 1] for nom, part in d._asdict().items()}
    par_mode = {}
    for mode in sorted(d.train[MODE].unique()):
        par_mode[mode] = {}
        for nom, part in d._asdict().items():
            i = (part[MODE] == mode).to_numpy()
            par_mode[mode][nom] = float(roc_auc_score(part[TARGET][i], p[nom][i]))

    taux = d.train.groupby(groupe(d.train))[TARGET].mean()
    seuil = json.loads(s.info_path.read_text(encoding="utf-8"))["seuil"]
    resultat = mesurer(d.test[TARGET], p["test"] >= seuil, p["test"])
    precision, rappel, _ = precision_recall_curve(d.test[TARGET], p["test"])
    # Délai réel : lu ici pour comprendre les données, jamais donné au modèle
    reel = pd.read_csv(s.data_path, encoding="latin-1", usecols=[MODE, DATE, "Days for shipping (real)"])
    reel = reel[pd.to_datetime(reel[DATE]) < "2017-01-01"]
    delais = pd.crosstab(reel[MODE], reel["Days for shipping (real)"], normalize="index")
    sortie = arrondir({
        "variantes_validation": variantes,
        "auc_dans_chaque_mode": par_mode,
        "taux_retard_entrainement": taux.to_dict(),
        "auc_test_regle_mode_et_midi": float(roc_auc_score(d.test[TARGET], groupe(d.test).map(taux))),
        "test_precision_a_rappel_0.80": float(precision[rappel >= 0.80].max()),
        "test_rappel_a_precision_0.70": float(rappel[precision >= 0.70].max()),
        "test_60pct_signalees": mesurer(d.test[TARGET], p["test"] >= np.quantile(p["test"], 0.40)),
        "repere_groupes_seuls_test": repere(d.train, d.test),
        "delai_reel_entrainement": {m: {str(k): float(v) for k, v in r.items()} for m, r in delais.iterrows()},
    })
    (SORTIE / "essais.json").write_text(json.dumps(sortie, indent=2, ensure_ascii=False), encoding="utf-8")
    figure(d.test, p["test"], resultat, baselines(d.train, d.test))
    print(json.dumps(sortie, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

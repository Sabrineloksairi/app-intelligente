import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import fbeta_score

from livrai.config import COUT_FN, COUT_FP, TARGET
from livrai.metrics import baselines, choisir_seuil, criteres, mesurer, seuil_de_precision


def test_cout_et_f2():
    y, a = [1, 1, 1, 0, 0], [1, 0, 0, 1, 0]
    m = mesurer(y, a)
    assert m["cout_eur"] == 2 * 15 + 1 * 4
    assert m["f2"] == pytest.approx(fbeta_score(y, a, beta=2))
    assert m["taux_alerte"] == 0.4


def test_seuil_identique_a_une_recherche_exhaustive():
    rng = np.random.default_rng(0)
    for _ in range(20):
        p = rng.integers(0, 20, 80) / 20                     # beaucoup d'égalités
        y = (rng.random(80) < p).astype(int)
        possibles = [t for t in np.append(np.unique(p), 2.0) if (p >= t).mean() <= 0.6]
        attendu = min(mesurer(y, p >= t)["cout_eur"] for t in possibles)
        s = choisir_seuil(y, p)
        assert (p >= s).mean() <= 0.6
        assert mesurer(y, p >= s)["cout_eur"] == attendu


def test_seuil_ne_signale_rien_si_tout_est_a_l_heure():
    p = np.array([0.1, 0.5, 0.9])
    assert (p >= choisir_seuil([0, 0, 0], p)).sum() == 0


def test_seuil_de_precision():
    y, p = [1, 1, 0, 1, 0], [0.9, 0.8, 0.7, 0.6, 0.5]
    assert seuil_de_precision(y, p, 0.75) == 0.6
    assert seuil_de_precision([0, 0], [0.9, 0.8], 0.5) is None


def test_baselines():
    train = pd.DataFrame({"Shipping Mode": ["A", "A", "B", "B"], TARGET: [1, 1, 0, 0]})
    test = pd.DataFrame({"Shipping Mode": ["A", "B", "Inconnu"], TARGET: [1, 1, 0]})
    b = baselines(train, test)
    assert b["B1_mode_envoi"]["cout_eur"] == COUT_FN + COUT_FP
    assert b["B2_tout_signaler"]["rappel"] == 1.0


def test_les_deux_versions_des_criteres_sur_les_chiffres_de_la_passation():
    # Premier essai de Sabrine et baselines, tels que notés dans la passation du 23/12/2026
    f2 = lambda r, p: 5 * p * r / (4 * p + r)  # noqa: E731
    modele = {"rappel": 0.782, "precision": 0.674, "f2": f2(0.782, 0.674), "roc_auc": 0.776,
              "cout_eur": 64202, "taux_alerte": 0.639}
    base = {"B1_mode_envoi": {"f2": f2(0.545, 0.849), "cout_eur": 96963}, "B2_tout_signaler": {"cout_eur": 43756}}
    c = criteres(modele, base)
    assert list(c["conception"].values()) == [True, False, True]
    assert list(c["passation"].values()) == [False, False, False]

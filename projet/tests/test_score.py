"""Non-régression du score : une modification du code ne doit pas dégrader le modèle sans qu'on le voie.

La CI n'a pas le vrai CSV : elle vérifie la chaîne sur les données inventées, dont le score ne dit rien
du vrai problème. Le test sur les vraies données est sauté si le CSV est absent.
"""
import pytest

from livrai.config import FEATURES, ROOT, TARGET
from livrai.data import charger, decouper
from livrai.demo import fabriquer
from livrai.metrics import choisir_seuil, mesurer
from livrai.train import construire

VRAI_CSV = ROOT / "data" / "DataCoSupplyChainDataset.csv"


def scorer(chemin) -> dict:
    """Comme livrai.train : réglages par défaut, seuil choisi sur la validation, mesure sur le test."""
    train, val, test = decouper(charger(chemin))
    modele = construire("boosting").fit(train[FEATURES], train[TARGET])
    seuil = choisir_seuil(val[TARGET], modele.predict_proba(val[FEATURES])[:, 1])
    p = modele.predict_proba(test[FEATURES])[:, 1]
    return mesurer(test[TARGET], p >= seuil, p)


def verifier(mesures: dict, f2: float, roc_auc: float) -> None:
    """Tolère la baisse de 0,05 prévue par la conception (section 8, question 4).

    Le ROC-AUC est vérifié aussi, car le F2 monte dès qu'on signale plus de commandes.
    """
    assert mesures["f2"] >= f2 - 0.05
    assert mesures["roc_auc"] >= roc_auc - 0.05


def test_score_sur_donnees_inventees(tmp_path):
    chemin = tmp_path / "demo.csv"
    fabriquer(20_000).to_csv(chemin, index=False, encoding="latin-1")
    verifier(scorer(chemin), f2=0.751, roc_auc=0.752)


@pytest.mark.skipif(not VRAI_CSV.exists(), reason="le vrai CSV n'est pas dans Git")
def test_score_sur_le_vrai_csv():
    verifier(scorer(VRAI_CSV), f2=0.770, roc_auc=0.777)

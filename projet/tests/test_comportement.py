"""Comportement du modèle : des réactions attendues par le métier, quel que soit son score."""
import pytest

from livrai.api.schemas import EXEMPLE, Commande, en_tableau
from livrai.config import get_settings
from livrai.data import decouper
from livrai.importance import importances
from livrai.predict import GROUPES, Predictor

DELAIS = {"Standard Class": 4, "Second Class": 2, "First Class": 1, "Same Day": 0}


@pytest.fixture(scope="module")
def risque(entraine):
    predictor = Predictor.load(get_settings())

    def _risque(**changements):
        return predictor.predict(en_tableau([Commande(**EXEMPLE | changements)]))[0]["probabilite"]
    return _risque


def test_le_numero_de_commande_ne_change_rien(risque):
    assert risque(id_commande="1") == risque(id_commande="999999")


def test_first_class_plus_risque_que_standard(risque):
    """Dans DataCo : 96 % de retards en First Class, 38 % en Standard Class."""
    r = {m: risque(mode_envoi=m, delai_promis_jours=d) for m, d in DELAIS.items()}
    assert r["First Class"] > r["Second Class"] > r["Standard Class"]


def test_un_centime_ne_fait_pas_basculer_le_risque(risque):
    assert abs(risque(prix_produit=59.99) - risque(prix_produit=60.00)) < 0.05


def test_valeurs_jamais_vues_acceptees(risque):
    assert 0 <= risque(pays="Pays inconnu", region="Région inconnue", categorie="Nouveau rayon") <= 1


def test_le_mode_d_envoi_compte_le_plus(entraine, commandes):
    baisses = importances(Predictor.load(get_settings()).modele, decouper(commandes).test, repetitions=2)
    assert next(iter(baisses)) == "mode d'envoi"
    assert set(baisses) == set(GROUPES)

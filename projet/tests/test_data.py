import pandas as pd
import pytest

from livrai.config import DATE, FEATURES, ID, INTERDITES, TARGET
from livrai.data import ajouter_variables, charger, decouper, verifier_colonnes
from livrai.demo import fabriquer


def test_aucune_colonne_personnelle_ni_de_fuite(dossier, commandes):
    brut = pd.read_csv(dossier / "commandes.csv", encoding="latin-1", nrows=1)
    assert set(INTERDITES) <= set(brut.columns)              # elles sont bien dans le fichier d'origine
    assert set(commandes.columns) == {*FEATURES, TARGET, DATE, ID}
    assert not set(FEATURES) & {*INTERDITES, TARGET, DATE, ID}


def test_une_colonne_interdite_est_refusee(commandes):
    with pytest.raises(ValueError, match="Order Status"):
        verifier_colonnes(commandes.assign(**{"Order Status": "COMPLETE"}))


def test_decoupage_dans_l_ordre_des_dates(commandes):
    train, val, test = decouper(commandes)
    assert train[DATE].max() < pd.Timestamp("2017-01-01") <= val[DATE].min()
    assert val[DATE].max() < pd.Timestamp("2017-07-01") <= test[DATE].min()
    assert len(train) + len(val) + len(test) == len(commandes)


def test_variables_de_date():
    df = fabriquer(1).assign(**{DATE: "1/31/2018 22:56"})    # le format du fichier DataCo
    ligne = ajouter_variables(df).iloc[0]
    assert (ligne["jour_semaine"], ligne["mois"], ligne["heure"]) == (2, 1, 22)


def test_colonne_manquante(tmp_path):
    fabriquer(5).drop(columns="Market").to_csv(tmp_path / "x.csv", index=False, encoding="latin-1")
    with pytest.raises(ValueError, match="Market"):
        charger(tmp_path / "x.csv")

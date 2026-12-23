import json

import mlflow

from livrai.config import FEATURES, get_settings
from livrai.tracking import MODELE


def test_artefacts(entraine):
    s = get_settings()
    info = json.loads(s.info_path.read_text(encoding="utf-8"))
    assert info["features"] == FEATURES
    assert 0 < info["seuil"] < 1
    assert json.loads(s.metrics_path.read_text(encoding="utf-8")) == entraine
    assert entraine["validation"]["taux_alerte"] <= 0.60
    assert entraine["B2_tout_signaler"]["rappel"] == 1.0
    assert set(entraine["par_marche"]) == {"Europe", "LATAM", "Pacific Asia", "USCA", "Africa"}


def test_mlflow_ne_promeut_que_si_les_criteres_sont_atteints(entraine):
    runs = mlflow.search_runs(experiment_names=["livrai"])
    assert runs["metrics.test_cout_eur"].iloc[-1] == entraine["test"]["cout_eur"]
    atteints = all(entraine["criteres"]["conception"].values())
    inscrits = [m.name for m in mlflow.MlflowClient().search_registered_models()]
    assert inscrits == ([MODELE] if atteints else [])


def test_promotion_au_registre(env, commandes):
    from livrai.config import TARGET
    from livrai.tracking import enregistrer_run
    from livrai.train import construire

    petit = commandes.head(300)
    m = construire("logreg").fit(petit[FEATURES], petit[TARGET])
    enregistrer_run({}, {"x": 1.0}, m, petit[FEATURES].head(2), "abc", promouvoir=True)
    client = mlflow.MlflowClient()
    assert client.get_model_version_by_alias(MODELE, "production")
    client.delete_registered_model(MODELE)

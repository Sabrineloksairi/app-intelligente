"""Données inventées, modèle et journaux dans un dossier temporaire : le vrai CSV n'est pas nécessaire."""
import os

import pytest
from fastapi.testclient import TestClient

from livrai.data import charger
from livrai.demo import fabriquer

CLE = "cle-de-test"


@pytest.fixture(scope="session")
def dossier(tmp_path_factory):
    d = tmp_path_factory.mktemp("livrai")
    fabriquer(6000).to_csv(d / "commandes.csv", index=False, encoding="latin-1")
    return d


@pytest.fixture(scope="session")
def commandes(dossier):
    return charger(dossier / "commandes.csv")


@pytest.fixture(scope="session")
def env(dossier):
    """Toute la configuration, MLflow compris, dans le dossier temporaire."""
    mp, avant = pytest.MonkeyPatch(), os.getcwd()
    mp.setenv("LIVRAI_DATA_PATH", str(dossier / "commandes.csv"))
    mp.setenv("LIVRAI_MODELS_DIR", str(dossier / "models"))
    mp.setenv("LIVRAI_LOG_DIR", str(dossier / "logs"))
    mp.setenv("LIVRAI_INDEX_DIR", str(dossier / "index"))
    mp.setenv("LIVRAI_API_KEY", CLE)
    mp.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(dossier / 'mlflow.db').as_posix()}")
    os.chdir(dossier)
    yield dossier
    os.chdir(avant)
    mp.undo()


@pytest.fixture(scope="session")
def entraine(env):
    from livrai.train import main

    return main(["--max-iter", "40"])


@pytest.fixture
def client(entraine):
    from livrai.api.main import app

    with TestClient(app) as c:
        yield c

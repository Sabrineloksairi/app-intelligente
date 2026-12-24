"""Suivi des entraînements avec MLflow. Voir les runs : mlflow ui --backend-store-uri sqlite:///mlflow.db"""
import hashlib
import os
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")     # rien ne sort de la machine

import mlflow
import mlflow.sklearn

EXPERIENCE = "livrai"
MODELE = "livrai-retard"


def md5(chemin: Path) -> str:
    """L'empreinte des données : la même que celle écrite par DVC dans le fichier .dvc."""
    with open(chemin, "rb") as f:
        return hashlib.file_digest(f, "md5").hexdigest()


def enregistrer_run(params: dict, metriques: dict, modele, exemple, data_md5: str, promouvoir: bool) -> str:
    """Enregistre le run ; inscrit le modèle au registre (alias « production ») seulement si promouvoir."""
    mlflow.set_experiment(EXPERIENCE)
    with mlflow.start_run() as run:
        mlflow.log_params(params | {"data_md5": data_md5})
        mlflow.log_metrics(metriques)
        mlflow.set_tag("promu", str(promouvoir).lower())
        info = mlflow.sklearn.log_model(
            modele, name="model", input_example=exemple, serialization_format="cloudpickle",
            registered_model_name=MODELE if promouvoir else None,
        )
        if promouvoir:
            mlflow.MlflowClient().set_registered_model_alias(
                MODELE, "production", info.registered_model_version)
    return run.info.run_id

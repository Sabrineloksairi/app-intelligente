"""Configuration de LivrAI : colonnes, coûts, dates de découpage, chemins et réglages."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 42

# --- Colonnes du fichier DataCo -------------------------------------------------
TARGET = "Late_delivery_risk"
DATE = "order date (DateOrders)"
DATE_FORMAT = "%m/%d/%Y %H:%M"
ID = "Order Id"                      # numéro technique, jamais donné au modèle

CATEGORIELLES = [
    "Shipping Mode", "Market", "Order Region", "Order Country",
    "Category Name", "Department Name", "Customer Segment", "Type",
]
NUMERIQUES = [
    "Days for shipment (scheduled)", "Order Item Quantity", "Product Price", "Order Item Discount Rate",
]
TEMPORELLES = ["jour_semaine", "mois", "heure"]          # tirées de la date de commande
FEATURES = CATEGORIELLES + NUMERIQUES + TEMPORELLES      # contrat d'entrée du modèle : noms et ordre

# Connues seulement après l'expédition : elles « contiennent » la réponse
FUITES = [
    "Days for shipping (real)", "Delivery Status", "shipping date (DateOrders)", "Order Status",
]
# Données personnelles, et localisation trop précise pour être nécessaire
PERSONNELLES = [
    "Customer Fname", "Customer Lname", "Customer Email", "Customer Password", "Customer Street",
    "Customer Zipcode", "Customer City", "Customer State", "Customer Country", "Customer Id",
    "Order Customer Id", "Latitude", "Longitude", "Order City", "Order State", "Order Zipcode",
]
INTERDITES = FUITES + PERSONNELLES

# --- Découpage chronologique ----------------------------------------------------
DEBUT_VALIDATION = "2017-01-01"
DEBUT_TEST = "2017-07-01"

# --- Coûts et règles de décision ------------------------------------------------
COUT_FN = 15                         # euros : retard non prévu
COUT_FP = 4                          # euros : fausse alerte
TAUX_ALERTE_MAX = 0.60               # au-delà, trier les commandes n'a plus d'intérêt
PRECISION_PREVENIR = 0.85            # « prévenir le client » : retard presque certain sur la validation

MAX_LOT = 500                        # commandes par appel à /v1/predict/batch


@dataclass(frozen=True)
class Settings:
    data_path: Path
    models_dir: Path
    log_dir: Path
    api_key: str | None = None
    admin_key: str | None = None     # documents réservés et réindexation
    cors_origins: tuple[str, ...] = ()
    # Bonus RAG : les procédures, et Ollama en local
    corpus_dir: Path = ROOT / "corpus"
    index_dir: Path = ROOT / "index"
    llm_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:3b"
    embed_model: str = "qwen3-embedding:0.6b"

    @property
    def model_path(self) -> Path:
        return self.models_dir / "model.joblib"

    @property
    def info_path(self) -> Path:
        return self.models_dir / "model_info.json"

    @property
    def metrics_path(self) -> Path:
        return self.models_dir / "metrics.json"

    @property
    def predictions_log(self) -> Path:
        return self.log_dir / "predictions.jsonl"

    @property
    def decisions_log(self) -> Path:
        return self.log_dir / "decisions.jsonl"


def get_settings() -> Settings:
    """Lit l'environnement à chaque appel, pour que les tests puissent le modifier."""
    origines = os.getenv("LIVRAI_CORS_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500")
    return Settings(
        data_path=Path(os.getenv("LIVRAI_DATA_PATH", str(ROOT / "data" / "DataCoSupplyChainDataset.csv"))),
        models_dir=Path(os.getenv("LIVRAI_MODELS_DIR", str(ROOT / "models"))),
        log_dir=Path(os.getenv("LIVRAI_LOG_DIR", str(ROOT / "logs"))),
        api_key=os.getenv("LIVRAI_API_KEY") or None,
        admin_key=os.getenv("LIVRAI_ADMIN_KEY") or None,
        cors_origins=tuple(o.strip() for o in origines.split(",") if o.strip()),
        corpus_dir=Path(os.getenv("LIVRAI_CORPUS_DIR", str(ROOT / "corpus"))),
        index_dir=Path(os.getenv("LIVRAI_INDEX_DIR", str(ROOT / "index"))),
        llm_url=os.getenv("LIVRAI_LLM_URL", "http://localhost:11434"),
        llm_model=os.getenv("LIVRAI_LLM_MODEL", "qwen2.5:3b"),
        embed_model=os.getenv("LIVRAI_EMBED_MODEL", "qwen3-embedding:0.6b"),
    )

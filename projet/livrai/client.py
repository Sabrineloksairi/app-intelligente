"""Client Python de l'API, utilisé par l'interface ; lit aussi le CSV des commandes du jour."""
import httpx
import pandas as pd

from livrai.api.schemas import COLONNES
from livrai.config import DATE, ID, MAX_LOT


class APIError(Exception):
    def __init__(self, status_code: int, detail):
        super().__init__(f"Erreur {status_code} : {detail}")
        self.status_code, self.detail = status_code, detail


class LivraiClient:
    def __init__(self, url: str = "http://localhost:8000", api_key: str | None = None,
                 http: httpx.Client | None = None):
        self.http = http or httpx.Client(base_url=url, timeout=200.0)
        self.entetes = {"X-API-Key": api_key} if api_key else {}

    def _post(self, chemin: str, corps: dict) -> dict:
        r = self.http.post(chemin, json=corps, headers=self.entetes)
        if not r.is_success:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text[:200]
            raise APIError(r.status_code, detail)
        return r.json()

    def predict(self, commande: dict) -> dict:
        return self._post("/v1/predict", commande)

    def predict_batch(self, commandes: list[dict]) -> list[dict]:
        """Envoie par paquets de 500 : un gros fichier passe quand même."""
        sorties = []
        for i in range(0, len(commandes), MAX_LOT):
            sorties += self._post("/v1/predict/batch", {"commandes": commandes[i:i + MAX_LOT]})["predictions"]
        return sorties

    def question(self, texte: str) -> dict:
        return self._post("/v1/question", {"question": texte})

    def decision(self, **corps) -> dict:
        return self._post("/v1/decisions", corps)


def lire_commandes(fichier) -> list[dict]:
    """Le CSV du matin (colonnes DataCo) -> commandes de l'API. Les autres colonnes ne sont pas lues.

    Lève ValueError si une colonne manque ou si une valeur est illisible.
    """
    utiles = {ID, *COLONNES.values()}

    def lire(encodage: str) -> pd.DataFrame:
        return pd.read_csv(fichier, encoding=encodage, usecols=lambda c: c in utiles)

    try:
        df = lire("utf-8")
    except UnicodeDecodeError:                       # le fichier DataCo d'origine est en latin-1
        if hasattr(fichier, "seek"):
            fichier.seek(0)
        df = lire("latin-1")
    manquantes = sorted(utiles - set(df.columns))
    if manquantes:
        raise ValueError(f"Colonnes manquantes : {', '.join(manquantes)}")
    vides = [c for c in df.columns if df[c].isna().any()]
    if vides:
        raise ValueError(f"Valeurs vides dans : {', '.join(vides)}")
    df[DATE] = pd.to_datetime(df[DATE], format="mixed", dayfirst=False).dt.strftime("%Y-%m-%dT%H:%M:%S")
    df[ID] = df[ID].astype(str)
    df = df.rename(columns={v: k for k, v in COLONNES.items()} | {ID: "id_commande"})
    return df.astype(object).to_dict("records")

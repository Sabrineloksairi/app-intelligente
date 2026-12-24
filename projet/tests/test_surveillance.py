"""Compteurs de l'API, simulation et détection de dérive."""
import json

import pytest

from livrai import drift
from livrai.api.schemas import Commande
from livrai.client import LivraiClient
from livrai.monitoring import Compteurs, journaliser
from livrai.simulate import commandes_inventees


def test_compteurs():
    c = Compteurs()
    assert c.resume()["duree_moyenne_ms"] == 0
    for code, ms in [(200, 10), (200, 20), (401, 3), (503, 7)]:
        c.ajouter(code, ms)
    assert c.resume() == {"requetes": 4, "erreurs_serveur": 1, "duree_moyenne_ms": 10.0,
                          "par_code": {"200": 2, "401": 1, "503": 1}}


def test_stats_compte_les_requetes(client):
    avant = client.get("/stats").json()["requetes"]
    client.get("/health")
    assert client.get("/stats").json()["requetes"] == avant + 2


@pytest.fixture
def envoyer(client, tmp_path, monkeypatch):
    """Envoie des commandes inventées à l'API, avec un journal neuf ; rend le code de sortie de drift."""
    monkeypatch.setenv("LIVRAI_LOG_DIR", str(tmp_path))

    def _envoyer(n, mode=None):
        LivraiClient(api_key="cle-de-test", http=client).predict_batch(commandes_inventees(n, mode=mode))
        return drift.main([])
    return _envoyer


def test_pas_de_derive_sur_des_commandes_semblables(envoyer, capsys):
    assert envoyer(300) == 0
    assert "Pas de dérive" in capsys.readouterr().out


def test_derive_si_tout_part_en_first_class(envoyer, capsys):
    assert envoyer(300, mode="First Class") == 1
    derives = capsys.readouterr().out.split("Dérive sur : ")[1]
    assert "Shipping Mode" in derives and "taux d'alerte" in derives
    assert "Market" not in derives


def test_trop_peu_de_commandes_pour_juger(envoyer, capsys):
    assert envoyer(20) == 0
    assert "au moins 100" in capsys.readouterr().out


def test_journal_lisible_par_drift(tmp_path):
    c = Commande(**commandes_inventees(1)[0])
    journaliser(tmp_path / "p.jsonl", [c.model_dump() | {"action": "prioriser"}])
    assert json.loads((tmp_path / "p.jsonl").read_text("utf-8"))["mode_envoi"] == c.mode_envoi
    assert set(drift.CATEGORIES + drift.NUMERIQUES) <= set(drift.lire_journal(tmp_path / "p.jsonl").columns)


def test_cors_autorise_la_page_web_seulement(client):
    demande = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-api-key"}
    ok = client.options("/v1/predict", headers=demande | {"Origin": "http://localhost:5500"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5500"
    non = client.options("/v1/predict", headers=demande | {"Origin": "http://site-inconnu.example"})
    assert "access-control-allow-origin" not in non.headers

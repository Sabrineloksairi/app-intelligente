import json

import pytest
from conftest import CLE
from fastapi.testclient import TestClient

from livrai.api.main import app
from livrai.api.schemas import COLONNES, EXEMPLE, Commande
from livrai.client import APIError, LivraiClient, lire_commandes
from livrai.config import INTERDITES, get_settings
from livrai.demo import fabriquer

H = {"X-API-Key": CLE}


def test_health_est_publique(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["modele_charge"] is True


def test_predict(client):
    r = client.post("/v1/predict", json=EXEMPLE, headers=H)
    assert r.status_code == 200
    p = r.json()
    assert 0 <= p["probabilite"] <= 1
    assert p["id_commande"] == "1001"
    assert p["alerte"] == (p["action"] != "ne rien changer")
    assert len(p["facteurs"]) == 3
    assert p["facteurs"][0]["variable"] == "mode d'envoi"     # le facteur dominant ici


@pytest.mark.parametrize("cle", [None, "fausse", "clé-é"])
def test_401_sans_bonne_cle(client, cle):
    entetes = {"X-API-Key": cle.encode()} if cle else {}
    for route, corps in [("/v1/predict", EXEMPLE), ("/v1/predict/batch", {"commandes": [EXEMPLE]}),
                         ("/v1/decisions", {})]:
        assert client.post(route, json=corps, headers=entetes).status_code == 401


@pytest.mark.parametrize("champ", [
    {"quantite": -1}, {"mode_envoi": "Drone"}, {"taux_remise": 2}, {"date_commande": "hier"},
    {"Order Status": "COMPLETE"}, {"Customer Email": "a@b.c"},
])
def test_422_si_entree_invalide_ou_interdite(client, champ):
    assert client.post("/v1/predict", json=EXEMPLE | champ, headers=H).status_code == 422


def test_schema_sans_colonne_interdite():
    assert set(COLONNES) | {"id_commande"} == set(Commande.model_fields)
    assert not set(COLONNES.values()) & set(INTERDITES)


def test_batch_egal_aux_appels_un_par_un(client):
    lot = [EXEMPLE, EXEMPLE | {"mode_envoi": "Standard Class", "delai_promis_jours": 4, "pays": "Jamais vu"}]
    r = client.post("/v1/predict/batch", json={"commandes": lot}, headers=H).json()["predictions"]
    assert r == [client.post("/v1/predict", json=c, headers=H).json() for c in lot]


def test_batch_de_501_refuse(client):
    assert client.post("/v1/predict/batch", json={"commandes": [EXEMPLE] * 501}, headers=H).status_code == 422
    assert client.post("/v1/predict/batch", json={"commandes": []}, headers=H).status_code == 422


def test_503_sans_modele(entraine, monkeypatch, tmp_path):
    monkeypatch.setenv("LIVRAI_MODELS_DIR", str(tmp_path))
    with TestClient(app) as c:
        assert c.get("/health").json()["modele_charge"] is False
        assert c.post("/v1/predict", json=EXEMPLE, headers=H).status_code == 503


def test_decision_enregistree(client):
    corps = {"id_commande": "7", "action_proposee": "prioriser", "probabilite": 0.6, "decision": "refusée"}
    assert client.post("/v1/decisions", json=corps, headers=H).status_code == 201
    ligne = json.loads(get_settings().decisions_log.read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["decision"] == "refusée"


def test_client_lit_un_csv_dataco_sans_envoyer_les_colonnes_interdites(client, tmp_path):
    fabriquer(620).to_csv(tmp_path / "jour.csv", index=False, encoding="latin-1")      # accents en latin-1
    commandes = lire_commandes(tmp_path / "jour.csv")
    assert set(commandes[0]) == set(Commande.model_fields)
    api = LivraiClient(api_key=CLE, http=client)
    assert len(api.predict_batch(commandes)) == 620                                   # deux paquets
    with pytest.raises(APIError) as e:
        LivraiClient(api_key="non", http=client).predict(EXEMPLE)
    assert e.value.status_code == 401

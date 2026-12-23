from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from livrai.client import APIError, LivraiClient

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app.py")
P = {"probabilite": 0.91, "alerte": True, "action": "prévenir le client", "id_commande": "42",
     "facteurs": [{"variable": "mode d'envoi", "effet": 0.36}], "seuil": 0.4, "version_modele": "t"}
COMMANDE = {"mode_envoi": "First Class", "pays": "Francia"}


@pytest.fixture
def ui():
    return AppTest.from_file(APP, default_timeout=30)


def test_commande_isolee(ui, monkeypatch):
    recu = {}
    monkeypatch.setattr(LivraiClient, "predict", lambda self, c: recu.update(c) or P)
    at = ui.run()
    at.button[0].click().run()
    assert not at.exception
    assert at.metric[0].value == "91%"
    assert recu["delai_promis_jours"] == 4                   # déduit du mode Standard Class


def test_refuser_une_commande(ui, monkeypatch):
    decisions = []
    monkeypatch.setattr(LivraiClient, "decision", lambda self, **c: decisions.append(c) or {"enregistree": True})
    ui.session_state["predictions"] = [COMMANDE | P, COMMANDE | P | {"id_commande": "43", "alerte": False}]
    ui.session_state["decisions"] = {}
    at = ui.run()
    assert [m.value for m in at.metric] == ["2", "1", "0"]
    at.button(key="non-0").click().run()
    assert not at.exception
    assert decisions[0]["id_commande"] == "42" and decisions[0]["decision"] == "refusée"
    assert at.metric[2].value == "1"


def test_erreur_de_cle_affichee(ui, monkeypatch):
    def refus(self, c):
        raise APIError(401, "Clé API absente ou invalide")
    monkeypatch.setattr(LivraiClient, "predict", refus)
    at = ui.run()
    at.button[0].click().run()
    assert "401" in at.error[0].value


def test_question_sur_une_procedure(ui, monkeypatch):
    rep = {"reponse": "30 jours.", "sources": ["procedure_retour.md"], "extrait": "Le client a 30 jours."}
    monkeypatch.setattr(LivraiClient, "question", lambda self, q: rep)
    at = ui.run()
    next(t for t in at.text_input if "procédure" in t.label).input("Quel délai de retour ?")
    next(b for b in at.button if b.label == "Demander").click().run()
    assert at.info[0].value == "30 jours."
    assert any("Le client a 30 jours." in m.value for m in at.markdown)
    assert any("procedure_retour.md" in c.value for c in at.caption)

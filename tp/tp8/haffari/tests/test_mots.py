"""Exercice 6 : la recherche par les mots, sans modèle d'embedding."""
from maintai.rag.mots import chercher_mots, mots_utiles

MORCEAUX = [
    {"source": "vibration.md", "texte": "La vibration du palier dépasse le seuil : arrêter la machine."},
    {"source": "dechets.md", "texte": "Les chiffons pleins d'huile vont dans le fût rouge."},
]


def test_les_mots_courts_sont_ignores():
    assert mots_utiles("Où est le fût de la pompe ?") == {"pompe"}


def test_le_morceau_qui_partage_le_plus_de_mots_arrive_premier():
    resultats = chercher_mots("Où jeter les chiffons pleins d'huile ?", MORCEAUX, k=2)
    assert resultats[0]["source"] == "dechets.md"
    assert resultats[0]["score"] > resultats[1]["score"]


def test_aucun_mot_commun_donne_un_score_nul():
    assert chercher_mots("xyz", MORCEAUX, k=1)[0]["score"] == 0

"""Commande livrai-predict : les commandes à risque d'un CSV, dans le terminal, sans API.

Usage : livrai-predict exemples/commandes_du_jour.csv
        livrai-predict exemples/commandes_du_jour.csv --toutes
"""
import argparse
import sys
from pathlib import Path

from livrai import __version__
from livrai.api.schemas import Commande, en_tableau
from livrai.client import lire_commandes
from livrai.config import get_settings
from livrai.predict import Predictor


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="livrai-predict", description="Risque de retard des commandes d'un CSV.")
    p.add_argument("fichier", type=Path, help="CSV aux colonnes de DataCo")
    p.add_argument("--toutes", action="store_true", help="affiche aussi les commandes sans alerte")
    p.add_argument("--version", action="version", version=f"livrai {__version__}")
    args = p.parse_args(argv)
    s = get_settings()
    try:
        predictor = Predictor.load(s)
        commandes = [Commande(**c) for c in lire_commandes(args.fichier)]      # mêmes contrôles que l'API
    except FileNotFoundError as e:
        print(f"Fichier introuvable : {e.filename}", file=sys.stderr)
        if str(e.filename) != str(args.fichier):
            print("Entraînez le modèle (python -m livrai.train) ou indiquez son dossier dans LIVRAI_MODELS_DIR.",
                  file=sys.stderr)
        return 1
    except ValueError as e:                  # colonne manquante, ou valeur refusée par Pydantic
        print(f"CSV refusé : {e}", file=sys.stderr)
        return 1
    if not commandes:
        print("Aucune commande dans ce fichier.")
        return 0
    lignes = list(zip(commandes, predictor.predict(en_tableau(commandes)), strict=True))
    for c, r in sorted(lignes, key=lambda x: -x[1]["probabilite"]):
        if r["alerte"] or args.toutes:
            print(f"{c.id_commande:>8}  {r['probabilite']:>4.0%}  {r['action']:<20}  {c.mode_envoi}, {c.pays}")
    print(f"{sum(r['alerte'] for _, r in lignes)} alertes sur {len(lignes)} commandes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

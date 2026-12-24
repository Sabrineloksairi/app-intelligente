"""Dérive : les commandes reçues par l'API ressemblent-elles encore à celles de l'entraînement ?

- nombres : écart entre les deux moyennes, en écarts-types de l'entraînement ;
- catégories : part des commandes qui a changé de catégorie (0 = mêmes proportions, 1 = tout a changé) ;
- alertes : écart entre le taux d'alerte reçu et celui mesuré sur la validation.

Les variables de date sont laissées de côté : une journée n'a jamais la répartition d'une année.
Le pays et le produit aussi : ils ont trop de valeurs pour quelques centaines de commandes.

Usage : python -m livrai.drift        lit le CSV d'entraînement et logs/predictions.jsonl
Code de sortie : 0 si tout va bien, 1 si une variable dérive.
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from livrai.api.schemas import COLONNES
from livrai.config import NUMERIQUES, get_settings
from livrai.data import charger, decouper
from livrai.demo import DEMO_CSV

CATEGORIES = ["Shipping Mode", "Market", "Department Name", "Customer Segment", "Type"]
LIMITE_NOMBRE = 0.5                  # en écarts-types
LIMITE_PART = 0.2                    # 20 % des commandes
MINIMUM = 100                        # en dessous, le hasard suffit à créer un écart


def comparer(reference: pd.DataFrame, recues: pd.DataFrame) -> dict[str, tuple[float, bool]]:
    """Pour chaque variable : son écart, et si cet écart dépasse la limite."""
    rapport = {}
    for c in NUMERIQUES:
        ecart = float(abs(recues[c].mean() - reference[c].mean()) / reference[c].std())
        rapport[c] = (ecart, ecart > LIMITE_NOMBRE)
    for c in CATEGORIES:
        parts = pd.concat([reference[c].value_counts(normalize=True), recues[c].value_counts(normalize=True)],
                          axis=1).fillna(0)
        ecart = float((parts.iloc[:, 0] - parts.iloc[:, 1]).abs().sum() / 2)
        rapport[c] = (ecart, ecart > LIMITE_PART)
    return rapport


def lire_journal(chemin: Path) -> pd.DataFrame:
    if not chemin.exists():
        return pd.DataFrame()
    return pd.read_json(chemin, lines=True).rename(columns=COLONNES)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m livrai.drift")
    p.add_argument("--demo", action="store_true", help="compare aux données inventées de livrai.demo")
    args = p.parse_args(argv)
    s = get_settings()
    recues = lire_journal(s.predictions_log)
    if len(recues) < MINIMUM:
        print(f"{len(recues)} commandes reçues : il en faut au moins {MINIMUM} pour juger.")
        return 0
    reference = decouper(charger(DEMO_CSV if args.demo else s.data_path)).train
    rapport = comparer(reference, recues)
    prevu = json.loads(s.metrics_path.read_text(encoding="utf-8"))["validation"]["taux_alerte"]
    ecart = abs(float((recues["action"] != "ne rien changer").mean()) - prevu)
    rapport["taux d'alerte"] = (ecart, ecart > LIMITE_PART)

    print(f"{len(recues)} commandes reçues, comparées à {len(reference)} lignes d'entraînement")
    for nom, (valeur, derive) in rapport.items():
        print(f"  {nom:<30} écart {valeur:.2f}   {'DÉRIVE' if derive else 'ok'}")
    derives = [nom for nom, (_, derive) in rapport.items() if derive]
    if derives:
        print(f"Dérive sur : {', '.join(derives)}. Vérifier les données, puis réentraîner si besoin.")
        return 1
    print("Pas de dérive.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

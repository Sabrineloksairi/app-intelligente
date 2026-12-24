"""Lecture du CSV DataCo, suppression des colonnes interdites, variables et découpage par date."""
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from livrai.config import (
    CATEGORIELLES,
    DATE,
    DATE_FORMAT,
    DEBUT_TEST,
    DEBUT_VALIDATION,
    FEATURES,
    ID,
    INTERDITES,
    NUMERIQUES,
    TARGET,
)

COLONNES_BRUTES = CATEGORIELLES + NUMERIQUES + [DATE]


class Decoupage(NamedTuple):
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


def ajouter_variables(df: pd.DataFrame) -> pd.DataFrame:
    """Les colonnes attendues par le modèle, à partir de colonnes connues au moment de la commande.

    Utilisée à l'entraînement ET par l'API : les deux calculent les variables de la même façon.
    """
    dates = df[DATE]
    if not pd.api.types.is_datetime64_any_dtype(dates):
        dates = pd.to_datetime(dates, format=DATE_FORMAT)
    out = df[CATEGORIELLES + NUMERIQUES].copy()
    for c in CATEGORIELLES:
        out[c] = out[c].astype(str).str.strip()
    out["jour_semaine"] = dates.dt.dayofweek          # 0 = lundi
    out["mois"] = dates.dt.month
    out["heure"] = dates.dt.hour
    return out[FEATURES]


def charger(chemin: Path) -> pd.DataFrame:
    """Rend les variables, la cible, la date et le numéro de commande, triés par date.

    Seules les colonnes autorisées sont lues : les données personnelles et les fuites
    n'entrent jamais en mémoire.
    """
    voulues = set(COLONNES_BRUTES + [TARGET, ID])
    df = pd.read_csv(chemin, encoding="latin-1", usecols=lambda c: c in voulues)
    manquantes = voulues - set(df.columns)
    if manquantes:
        raise ValueError(f"Colonnes manquantes dans {chemin} : {sorted(manquantes)}")
    prepare = ajouter_variables(df)
    prepare[TARGET] = df[TARGET].astype(int)
    prepare[DATE] = pd.to_datetime(df[DATE], format=DATE_FORMAT)
    prepare[ID] = df[ID]
    verifier_colonnes(prepare)
    return prepare.sort_values(DATE, kind="stable").reset_index(drop=True)


def verifier_colonnes(df: pd.DataFrame) -> None:
    """Échoue si une colonne personnelle ou de fuite est présente (SP1 de la conception)."""
    presentes = sorted(set(df.columns) & set(INTERDITES))
    if presentes:
        raise ValueError(f"Colonnes interdites : {presentes}")


def decouper(df: pd.DataFrame) -> Decoupage:
    """Passé pour apprendre, puis validation, puis test : jamais de mélange aléatoire."""
    avant, apres = pd.Timestamp(DEBUT_VALIDATION), pd.Timestamp(DEBUT_TEST)
    d = Decoupage(
        train=df[df[DATE] < avant],
        validation=df[(df[DATE] >= avant) & (df[DATE] < apres)],
        test=df[df[DATE] >= apres],
    )
    for nom, part in d._asdict().items():
        if part.empty:
            raise ValueError(f"Aucune commande dans la partie « {nom} »")
    return d

"""Faux jeu de données au format DataCo, pour les tests, la CI et une démonstration sans le vrai CSV.

Toutes les valeurs sont inventées. Les scores obtenus dessus ne disent RIEN du vrai problème.

Usage : python -m livrai.demo        écrit data/demo.csv et exemples/commandes_du_jour.csv
"""
import numpy as np
import pandas as pd

from livrai.config import DATE, DATE_FORMAT, FUITES, ID, PERSONNELLES, ROOT, TARGET

DEMO_CSV = ROOT / "data" / "demo.csv"
EXEMPLE_CSV = ROOT / "exemples" / "commandes_du_jour.csv"

MODES = {                            # mode : (délai promis, part des commandes, taux de retard inventé)
    "Standard Class": (4, 0.60, 0.38),
    "Second Class": (2, 0.20, 0.77),
    "First Class": (1, 0.15, 0.95),
    "Same Day": (0, 0.05, 0.46),
}
LIEUX = [                            # marché, région, pays
    ("Europe", "Western Europe", "Francia"),
    ("Europe", "Northern Europe", "Reino Unido"),
    ("LATAM", "Central America", "México"),
    ("LATAM", "South America", "Brasil"),
    ("Pacific Asia", "Southeast Asia", "Indonesia"),
    ("USCA", "West of USA", "Estados Unidos"),
    ("Africa", "North Africa", "Marruecos"),
]
PRODUITS = [                         # catégorie, rayon, prix
    ("Cleats", "Apparel", 59.99),
    ("Men's Footwear", "Apparel", 129.99),
    ("Fishing", "Fan Shop", 399.98),
    ("Electronics", "Footwear", 45.0),
]


def fabriquer(n: int = 6000, seed: int = 0, debut: str = "2015-01-01", fin: str = "2018-01-31") -> pd.DataFrame:
    """Un tableau aux colonnes de DataCo, colonnes interdites comprises (pour vérifier qu'on les retire)."""
    rng = np.random.default_rng(seed)
    noms = list(MODES)
    mode = rng.choice(noms, n, p=[MODES[m][1] for m in noms])
    lieu = rng.integers(len(LIEUX), size=n)
    produit = rng.integers(len(PRODUITS), size=n)
    minutes = int((pd.Timestamp(fin) - pd.Timestamp(debut)).total_seconds() // 60)
    dates = pd.Timestamp(debut) + pd.to_timedelta(rng.integers(minutes, size=n), unit="min")
    # Un petit effet du lieu et du mois : le modèle a quelque chose à apprendre en plus du mode
    p = np.array([MODES[m][2] for m in mode]) + 0.03 * (lieu - 3) + 0.05 * (dates.month >= 11)
    retard = (rng.random(n) < np.clip(p, 0.02, 0.98)).astype(int)
    df = pd.DataFrame({
        ID: np.arange(1, n + 1),
        "Shipping Mode": mode,
        "Days for shipment (scheduled)": [MODES[m][0] for m in mode],
        "Market": [LIEUX[i][0] for i in lieu],
        "Order Region": [LIEUX[i][1] for i in lieu],
        "Order Country": [LIEUX[i][2] for i in lieu],
        "Category Name": [PRODUITS[i][0] for i in produit],
        "Department Name": [PRODUITS[i][1] for i in produit],
        "Product Price": [PRODUITS[i][2] for i in produit],
        "Customer Segment": rng.choice(["Consumer", "Corporate", "Home Office"], n),
        "Type": rng.choice(["DEBIT", "TRANSFER", "PAYMENT", "CASH"], n),
        "Order Item Quantity": rng.integers(1, 6, n),
        "Order Item Discount Rate": rng.choice([0.0, 0.05, 0.1, 0.2], n),
        DATE: dates.strftime(DATE_FORMAT),
        TARGET: retard,
    })
    for c in FUITES + PERSONNELLES:
        df[c] = "FICTIF"
    return df


def main() -> None:
    DEMO_CSV.parent.mkdir(exist_ok=True)
    fabriquer(20_000).to_csv(DEMO_CSV, index=False, encoding="latin-1")
    EXEMPLE_CSV.parent.mkdir(exist_ok=True)
    jour = fabriquer(150, seed=1, debut="2018-01-31", fin="2018-02-01")
    # Le matin, on ne connaît ni le retard ni les colonnes interdites
    jour.drop(columns=[TARGET, *FUITES, *PERSONNELLES]).to_csv(EXEMPLE_CSV, index=False, encoding="utf-8")
    print(f"Données inventées : {DEMO_CSV} et {EXEMPLE_CSV}")


if __name__ == "__main__":
    main()

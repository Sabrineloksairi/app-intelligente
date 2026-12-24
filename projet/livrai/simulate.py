"""Envoie des commandes inventées à une API lancée, pour essayer la surveillance (/stats et livrai.drift).

Usage : LIVRAI_API_KEY=... python -m livrai.simulate
        LIVRAI_API_KEY=... python -m livrai.simulate --mode "First Class"      tout en First Class : dérive
"""
import argparse
import os
import sys
from io import StringIO

from livrai.client import LivraiClient, lire_commandes
from livrai.demo import MODES, fabriquer


def commandes_inventees(n: int, seed: int = 1, mode: str | None = None) -> list[dict]:
    df = fabriquer(n, seed)
    if mode is not None:
        df["Shipping Mode"], df["Days for shipment (scheduled)"] = mode, MODES[mode][0]
    return lire_commandes(StringIO(df.to_csv(index=False)))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m livrai.simulate")
    p.add_argument("--url", default=os.getenv("LIVRAI_API_URL", "http://localhost:8000"))
    p.add_argument("-n", type=int, default=200)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--mode", choices=list(MODES), help="toutes les commandes dans ce mode d'envoi")
    args = p.parse_args(argv)
    api = LivraiClient(args.url, os.getenv("LIVRAI_API_KEY"))
    sorties = api.predict_batch(commandes_inventees(args.n, args.seed, args.mode))
    print(f"{len(sorties)} commandes envoyées : {sum(p['alerte'] for p in sorties)} alertes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

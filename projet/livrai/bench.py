"""Mesure du critère C4 sur une API lancée : /v1/predict < 300 ms (95e centile), lot de 200 < 5 s.

Usage : LIVRAI_API_KEY=... python -m livrai.bench --url http://localhost:8000
"""
import argparse
import os
import sys
import time

import numpy as np

from livrai.api.schemas import EXEMPLE
from livrai.client import LivraiClient


def chrono(f) -> float:
    debut = time.perf_counter()
    f()
    return time.perf_counter() - debut


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m livrai.bench")
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("-n", type=int, default=100)
    args = p.parse_args(argv)
    api = LivraiClient(args.url, os.getenv("LIVRAI_API_KEY"))
    unitaire = float(np.percentile([chrono(lambda: api.predict(EXEMPLE)) for _ in range(args.n)], 95))
    lot = max(chrono(lambda: api.predict_batch([EXEMPLE] * 200)) for _ in range(5))
    ok = unitaire < 0.3 and lot < 5
    print(f"1 commande, 95e centile : {unitaire * 1000:.0f} ms · lot de 200, pire de 5 : {lot:.2f} s · "
          f"C4 {'atteint' if ok else 'NON atteint'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

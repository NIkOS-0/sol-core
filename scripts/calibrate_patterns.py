"""Calibrate per-template default thresholds: 95th percentile of DTW similarity on random walks (null), floor 0.8.

Usage: python scripts/calibrate_patterns.py [--walks 500]  -> prints a dict to paste into patterns/library.py CALIBRATED
"""

import argparse

import numpy as np

from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library
from sol_core.patterns.synthetic import random_walk


def null_p95(points, walks: int, seed: int = 11, n: int = 64, sigma: float = 0.02) -> float:
    rng = np.random.default_rng(seed)
    q = np.array(points)
    sims = [pattern_similarity(q, random_walk(n, rng, sigma), "dtw", 0.1) for _ in range(walks)]
    return float(np.percentile(sims, 95))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--walks", type=int, default=500)
    a = ap.parse_args()
    out = {}
    for t in default_library().list():
        p95 = null_p95(t.points, a.walks)
        out[t.id] = round(float(max(0.8, np.ceil(p95 * 100) / 100)), 2)
        print(f"{t.id:32s} null p95={p95:.3f} -> {out[t.id]}")
    print(out)


if __name__ == "__main__":
    main()

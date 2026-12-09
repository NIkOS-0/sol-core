"""Hypothesis H6: does shape similarity separate labeled positive and negative windows?

Usage: python -m sol_core.math.eval_dtw --fixtures fixtures/ --labels fixtures/labels/dtw_labels.json [--algorithm dtw]
Label rows: {"template", "pool", "timeframe", "end_ts", "label": 0|1, "window_bars": 64 (optional)}.
Windows must be labeled by looking at charts only, never at similarity values.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from sol_core.data.fixtures import FixtureProvider
from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library


def auc(scores_pos: list[float], scores_neg: list[float]) -> float:
    if not scores_pos or not scores_neg:
        return float("nan")
    wins = 0.0
    for p in scores_pos:
        for n in scores_neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(scores_pos) * len(scores_neg))


def evaluate_labels(labels_path: Path, fixtures: Path, algorithm: str = "dtw", band: float = 0.1) -> dict:
    lib, prov = default_library(), FixtureProvider(fixtures)
    scores: dict[str, dict[int, list[float]]] = defaultdict(lambda: {0: [], 1: []})
    skipped = 0
    for row in json.loads(Path(labels_path).read_text()):
        wb = int(row.get("window_bars", 64))
        o = prov.get_ohlcv(row["pool"], row["timeframe"], limit=wb, before_ts=int(row["end_ts"]) + 1)
        tpl = lib.get(row["template"])
        if o is None or len(o) < wb:
            skipped += 1
            continue
        series = o.volume if tpl.default_series == "volume" else o.close
        s = pattern_similarity(np.array(tpl.points), series, algorithm, band)  # type: ignore[arg-type]
        if s is None:
            skipped += 1
            continue
        scores[row["template"]][int(row["label"])].append(s)
    per = {t: {"n_pos": len(v[1]), "n_neg": len(v[0]), "auc": auc(v[1], v[0])} for t, v in scores.items()}
    all_pos = [s for v in scores.values() for s in v[1]]
    all_neg = [s for v in scores.values() for s in v[0]]
    return {"algorithm": algorithm, "per_template": per, "overall_auc": auc(all_pos, all_neg), "skipped": skipped}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", default="fixtures/")
    ap.add_argument("--labels", default="fixtures/labels/dtw_labels.json")
    ap.add_argument("--algorithm", default="dtw", choices=["dtw", "euclidean", "pearson"])
    a = ap.parse_args()
    print(json.dumps(evaluate_labels(Path(a.labels), Path(a.fixtures), a.algorithm), indent=2))


if __name__ == "__main__":
    main()

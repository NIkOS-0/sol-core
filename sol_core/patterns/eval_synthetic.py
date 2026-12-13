"""H6b: synthetic validation of shape search (similarity threshold + structural confirmation, multi-scale).

recall          — planted template instances (noise 0.4%/bar, time-warp ±20%, length 48–80 bars, amplitude 30%; volume ×6)
fpr_random_walk — random walks (sigma 2%/bar) accepted as the figure
fpr_real        — share of real fixture windows accepted (informative: real figures do occur, so this is not pure FPR)
Usage: python -m sol_core.patterns.eval_synthetic [--fixtures fixtures/]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from sol_core.dsl.models import PatternSpec
from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library
from sol_core.patterns.structure import validate_structure
from sol_core.patterns.synthetic import plant, random_walk

FLEX = tuple(np.linspace(0.7, 1.3, 7))


def accepted(template, series: np.ndarray, wb: int = 64) -> bool:
    """Same decision rule as the engine: any end-anchored scale with similarity ≥ threshold and structure not failed."""
    q = np.array(template.points)
    for k in FLEX:
        n = round(wb * k)
        if n > len(series):
            continue
        cand = series[-n:]
        s = pattern_similarity(q, cand, "dtw", 0.1)
        if s is None or s < template.default_min_similarity:
            continue
        if validate_structure(template.id, cand).ok is not False:
            return True
    return False


def evaluate(n_planted: int = 100, n_null: int = 300, seed: int = 1, fixtures: Path | None = None) -> dict:
    rng = np.random.default_rng(seed)
    lib = default_library()
    out = {}
    real_windows = []
    if fixtures is not None:
        from sol_core.data.fixtures import FixtureProvider
        prov = FixtureProvider(fixtures)
        for f in sorted((fixtures / "ohlcv").glob("*_15m.json")):
            o = prov.get_ohlcv(f.name.rsplit("_", 1)[0], "15m", limit=1000)
            if o is not None:
                real_windows += [(o.close[:e], o.volume[:e]) for e in range(84, len(o), 16)]
    for t in lib.list():
        amp = 5.0 if t.default_series == "volume" else 0.3
        hits = 0
        for _ in range(n_planted):
            n = int(rng.integers(48, 81))
            head = random_walk(40, rng, 0.004) * (1 if t.default_series == "price" else 1)
            fig = plant(t.points, n, amp, 0.004, 0.2, rng, base=float(head[-1]))
            fig = fig * (head[-1] / fig[0])  # continue the lead-in without a gap (figures that start at their top)
            hits += accepted(t, np.concatenate([head, fig]))
        fp = sum(accepted(t, random_walk(100, rng, 0.02)) for _ in range(n_null))
        r = {"recall": hits / n_planted, "fpr_random_walk": fp / n_null}
        if real_windows:
            acc = sum(accepted(t, v if t.default_series == "volume" else c) for c, v in real_windows)
            r["accept_rate_real"] = acc / len(real_windows)
        out[t.id] = r
    return {"per_template": out, "spec_defaults": PatternSpec(source="library", library_id="double_bottom").time_flex}


def pooled(seeds=(1, 5, 9), n_planted: int = 60, n_null: int = 400) -> dict:
    agg: dict[str, dict[str, list[float]]] = {}
    for seed in seeds:
        for tid, r in evaluate(n_planted, n_null, seed)["per_template"].items():
            a = agg.setdefault(tid, {"recall": [], "fpr_random_walk": []})
            a["recall"].append(r["recall"])
            a["fpr_random_walk"].append(r["fpr_random_walk"])
    return {tid: {k: round(float(np.mean(v)), 3) for k, v in a.items()} for tid, a in agg.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", default=None)
    ap.add_argument("--pooled", action="store_true", help="3 seeds × 400 nulls (the acceptance run)")
    a = ap.parse_args()
    if a.pooled:
        print(json.dumps(pooled(), indent=1))
    else:
        print(json.dumps(evaluate(fixtures=Path(a.fixtures) if a.fixtures else None), indent=1))


if __name__ == "__main__":
    main()

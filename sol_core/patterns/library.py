"""Built-in pattern templates (64 points each, generated from piecewise-linear key points + smoothing)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from sol_core.data.types import Timeframe

N_POINTS = 64


@dataclass(frozen=True)
class PatternTemplate:
    id: str
    name: str
    description: str
    points: tuple[float, ...]
    default_series: Literal["price", "volume"]
    default_timeframe: Timeframe
    tags: tuple[str, ...]
    default_min_similarity: float = 0.8
    status: Literal["stable", "beta"] = "stable"
    review: str | None = None  # human review on recorded data, accepted-and-real / accepted (before C7 tuning)


def _shape(keys: list[tuple[float, float]], smooth: int = 3) -> tuple[float, ...]:
    xs, ys = zip(*keys, strict=True)
    t = np.linspace(0.0, 1.0, N_POINTS)
    y = np.interp(t, xs, ys)
    if smooth > 1:
        k = np.ones(smooth) / smooth
        y = np.convolve(np.pad(y, smooth // 2, mode="edge"), k, mode="valid")[:N_POINTS]
    return tuple(round(float(v), 4) for v in y)


_TEMPLATES = [
    PatternTemplate("double_bottom", "Double bottom", "Two similar lows separated by a bounce, then a breakout above the middle peak.",
                    _shape([(0, 1.0), (0.2, 0.2), (0.4, 0.65), (0.6, 0.22), (0.85, 0.8), (1, 1.05)]), "price", "15m",
                    ("reversal", "bullish", "classic")),
    PatternTemplate("cup_and_handle", "Cup and handle", "Rounded U-shaped base followed by a small pullback (handle) near the rim.",
                    _shape([(0, 1.0), (0.1, 0.7), (0.25, 0.35), (0.4, 0.25), (0.55, 0.38), (0.7, 0.72), (0.8, 0.98),
                            (0.88, 0.86), (0.95, 0.9), (1, 1.02)], 5), "price", "1h", ("continuation", "bullish", "classic")),
    PatternTemplate("bull_flag", "Bull flag", "Sharp rally (pole) then a shallow downward-sloping consolidation.",
                    _shape([(0, 0.0), (0.35, 0.95), (0.45, 0.88), (0.55, 0.92), (0.65, 0.84), (0.75, 0.88), (0.85, 0.8),
                            (0.95, 0.84), (1, 0.82)], 1), "price", "15m", ("continuation", "bullish", "classic")),
    PatternTemplate("accumulation_range", "Accumulation range", "After a decline, price moves sideways in a tight range.",
                    _shape([(0, 1.0), (0.25, 0.3), (0.35, 0.36), (0.45, 0.28), (0.55, 0.35), (0.65, 0.29), (0.75, 0.36),
                            (0.85, 0.3), (1, 0.34)], 1), "price", "15m", ("behavioral", "base")),
    PatternTemplate("breakout_after_consolidation", "Breakout after consolidation", "Long flat range followed by a sharp move up.",
                    _shape([(0, 0.3), (0.15, 0.36), (0.3, 0.3), (0.45, 0.35), (0.6, 0.31), (0.75, 0.34), (0.82, 0.33), (1, 1.0)], 1),
                    "price", "15m", ("behavioral", "bullish", "breakout")),
    PatternTemplate("v_recovery", "V-shaped recovery", "Sharp drop followed by an equally sharp recovery.",
                    _shape([(0, 1.0), (0.5, 0.0), (1, 0.95)]), "price", "5m", ("reversal", "bullish")),
    PatternTemplate("pump_and_dump", "Pump and dump", "Fast spike up followed by a collapse below the starting level.",
                    _shape([(0, 0.15), (0.3, 0.2), (0.45, 1.0), (0.6, 0.35), (0.8, 0.1), (1, 0.05)]), "price", "5m",
                    ("behavioral", "bearish", "risk")),
    PatternTemplate("steady_uptrend", "Steady uptrend", "Consistent higher highs and higher lows.",
                    _shape([(0, 0.0), (0.15, 0.18), (0.22, 0.14), (0.4, 0.4), (0.48, 0.35), (0.66, 0.64), (0.74, 0.6),
                            (0.9, 0.88), (1, 1.0)], 1), "price", "1h", ("trend", "bullish")),
    PatternTemplate("rounded_top", "Rounded top", "Gradual rise, flattening and gradual decline (distribution).",
                    _shape([(0, 0.0), (0.2, 0.6), (0.4, 0.9), (0.5, 0.95), (0.6, 0.9), (0.8, 0.6), (1, 0.1)], 5), "price", "1h",
                    ("reversal", "bearish", "distribution")),
    PatternTemplate("volume_spike", "Volume spike", "Quiet volume followed by a sudden, sustained surge.",
                    _shape([(0, 0.1), (0.2, 0.15), (0.4, 0.1), (0.6, 0.14), (0.75, 0.12), (0.8, 1.0), (0.9, 0.75), (1, 0.85)], 1),
                    "volume", "15m", ("statistical", "volume")),
]


# Per-template default thresholds = max(0.8, 95th percentile of DTW similarity on random walks).
# Regenerate with scripts/calibrate_patterns.py (seed 11, 500 walks, sigma 0.02, 64 bars).
CALIBRATED: dict[str, float] = {"steady_uptrend": 0.87}

# Human review of every window the engine accepted on recorded fixtures (fixtures/labels/pattern_review.json).
# Templates below ~60% precision before tuning, or with too few positives to tune, are "beta": still searchable,
# but flagged in results and not suggested by the compiler by default.
REVIEW: dict[str, str] = {"volume_spike": "7/8", "steady_uptrend": "5/6", "pump_and_dump": "4/5",
                          "breakout_after_consolidation": "5/8", "v_recovery": "3/5", "rounded_top": "4/7",
                          "cup_and_handle": "2/5", "bull_flag": "2/8", "double_bottom": "1/5", "accumulation_range": "1/8"}
BETA = {"double_bottom", "accumulation_range", "bull_flag", "cup_and_handle"}

_TEMPLATES = [replace(t, default_min_similarity=CALIBRATED.get(t.id, 0.8), status="beta" if t.id in BETA else "stable",
                      review=REVIEW.get(t.id)) for t in _TEMPLATES]


class PatternLibrary:
    def __init__(self, templates: list[PatternTemplate]):
        self._t = {t.id: t for t in templates}

    def get(self, id: str) -> PatternTemplate:
        return self._t[id]

    def list(self) -> list[PatternTemplate]:
        return list(self._t.values())

    def ids(self) -> list[str]:
        return list(self._t)


def default_library() -> PatternLibrary:
    return PatternLibrary(_TEMPLATES)

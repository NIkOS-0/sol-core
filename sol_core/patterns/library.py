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


def _mirror(points: tuple[float, ...]) -> tuple[float, ...]:
    """Bearish twin of a bullish template: flip the y axis (DTW is z-normalised, so only the shape matters)."""
    hi, lo = max(points), min(points)
    return tuple(round(hi + lo - v, 4) for v in points)


# v0.1.1 — classic chart patterns (list: smart-trade.news «Паттерны в трейдинге»). Where that article contradicts
# common TA usage (bear pennant, rising wedge) we follow the conventional reading and say so in the description.
# Reversal figures end with the neckline/support break (confirmed); continuation and bilateral figures end inside
# the consolidation, i.e. before the breakout, which is when they are actionable.
_TRIPLE_BOTTOM = _shape([(0, 1.0), (0.15, 0.25), (0.3, 0.6), (0.45, 0.24), (0.6, 0.6), (0.75, 0.26), (0.9, 0.72), (1, 0.95)])
_INV_HS = _shape([(0, 1.0), (0.15, 0.45), (0.28, 0.72), (0.45, 0.08), (0.62, 0.72), (0.76, 0.45), (0.9, 0.74), (1, 0.97)])
_BULL_RECT = _shape([(0, 0.0), (0.25, 0.62), (0.32, 0.7), (0.4, 0.6), (0.48, 0.7), (0.56, 0.6), (0.64, 0.7), (0.72, 0.6),
                     (0.8, 0.69), (0.86, 0.62), (1, 1.0)], 1)
_BULL_PENNANT = _shape([(0, 0.0), (0.3, 0.95), (0.4, 0.7), (0.5, 0.9), (0.6, 0.75), (0.7, 0.87), (0.8, 0.79), (0.9, 0.84),
                        (1, 0.815)], 1)
_RISING_WEDGE = _shape([(0, 0.0), (0.12, 0.45), (0.22, 0.2), (0.36, 0.62), (0.48, 0.42), (0.6, 0.75), (0.7, 0.6), (0.8, 0.85),
                        (0.88, 0.76), (0.95, 0.92), (1, 0.86)], 1)

_TEMPLATES += [
    PatternTemplate("double_top", "Double top", "Two similar highs (an 'M') separated by a pullback, then a break below the middle trough.",
                    _mirror(_TEMPLATES[0].points), "price", "15m", ("reversal", "bearish", "classic")),
    PatternTemplate("triple_bottom", "Triple bottom", "Three lows at about the same level, then a break above the highs between them.",
                    _TRIPLE_BOTTOM, "price", "15m", ("reversal", "bullish", "classic")),
    PatternTemplate("triple_top", "Triple top", "Three highs at about the same level, then a break below the support between them.",
                    _mirror(_TRIPLE_BOTTOM), "price", "15m", ("reversal", "bearish", "classic")),
    PatternTemplate("inverse_head_and_shoulders", "Inverse head and shoulders",
                    "Three lows with the middle one deepest; confirmed when price closes above the neckline joining the highs.",
                    _INV_HS, "price", "15m", ("reversal", "bullish", "classic")),
    PatternTemplate("head_and_shoulders", "Head and shoulders",
                    "Three highs with the middle one highest; confirmed when price closes below the neckline joining the lows.",
                    _mirror(_INV_HS), "price", "15m", ("reversal", "bearish", "classic")),
    PatternTemplate("bull_rectangle", "Bull rectangle", "Rise, sideways range between flat support and resistance, then a close above resistance.",
                    _BULL_RECT, "price", "15m", ("continuation", "bullish", "classic")),
    PatternTemplate("bear_rectangle", "Bear rectangle", "Decline, sideways range between flat support and resistance, then a close below support.",
                    _mirror(_BULL_RECT), "price", "15m", ("continuation", "bearish", "classic")),
    PatternTemplate("bear_flag", "Bear flag", "Sharp drop (pole) then a shallow upward-sloping consolidation.",
                    _shape([(0, 1.0), (0.3, 0.05), (0.4, 0.15), (0.5, 0.1), (0.6, 0.22), (0.7, 0.17), (0.8, 0.29), (0.9, 0.24),
                            (1, 0.34)], 1), "price", "15m", ("continuation", "bearish", "classic")),
    PatternTemplate("bull_pennant", "Bull pennant", "Sharp rally then a small symmetrical triangle: swings narrow before the next leg.",
                    _BULL_PENNANT, "price", "15m", ("continuation", "bullish", "classic")),
    PatternTemplate("bear_pennant", "Bear pennant", "Sharp drop then a small symmetrical triangle: swings narrow before the next leg down.",
                    _mirror(_BULL_PENNANT), "price", "15m", ("continuation", "bearish", "classic")),
    PatternTemplate("inverted_cup_and_handle", "Inverted cup and handle",
                    "Rounded dome followed by a small bounce (handle) near the rim; bearish below the handle's low.",
                    _mirror(_TEMPLATES[1].points), "price", "1h", ("continuation", "bearish", "classic")),
    PatternTemplate("symmetrical_triangle", "Symmetrical triangle",
                    "Lower highs and higher lows converge; volatility shrinks before a breakout in either direction.",
                    _shape([(0, 0.0), (0.1, 1.0), (0.22, 0.05), (0.36, 0.88), (0.5, 0.18), (0.63, 0.76), (0.75, 0.3), (0.86, 0.63),
                            (0.95, 0.42), (1, 0.5)], 1), "price", "15m", ("bilateral", "classic")),
    PatternTemplate("rising_wedge", "Rising wedge",
                    "Higher highs and faster-rising higher lows converge; usually resolves downward (bearish).",
                    _RISING_WEDGE, "price", "15m", ("bilateral", "bearish", "classic")),
    PatternTemplate("falling_wedge", "Falling wedge",
                    "Lower lows and faster-falling lower highs converge; usually resolves upward (bullish).",
                    _mirror(_RISING_WEDGE), "price", "15m", ("bilateral", "bullish", "classic")),
]


# Per-template default thresholds = max(0.8, 95th percentile of DTW similarity on random walks).
# Regenerate with scripts/calibrate_patterns.py (seed 11, 500 walks, sigma 0.02, 64 bars).
# falling_wedge: null p95 gives 0.85, raised to 0.87: drifting random walks look like falling wedges, and the pooled
# end-to-end FPR (similarity + structure, 3×400 walks) was ~7% at 0.85 vs 5.2% at 0.87, recall 0.99.
CALIBRATED: dict[str, float] = {"steady_uptrend": 0.87, "rising_wedge": 0.85, "falling_wedge": 0.87}

# Human review of every window the engine accepted on recorded fixtures (fixtures/labels/pattern_review.json).
# Templates below ~60% precision before tuning, or with too few positives to tune, are "beta": still searchable,
# but flagged in results and not suggested by the compiler by default.
REVIEW: dict[str, str] = {"volume_spike": "7/8", "steady_uptrend": "5/6", "pump_and_dump": "4/5",
                          "breakout_after_consolidation": "5/8", "v_recovery": "3/5", "rounded_top": "4/7",
                          "cup_and_handle": "2/5", "bull_flag": "2/8", "double_bottom": "1/5", "accumulation_range": "1/8"}
BETA = {"double_bottom", "accumulation_range", "bull_flag", "cup_and_handle",
        # v0.1.1 additions: beta until reviewed on real windows (see scripts/llm_review.py)
        "double_top", "triple_bottom", "triple_top", "inverse_head_and_shoulders", "head_and_shoulders",
        "bull_rectangle", "bear_rectangle", "bear_flag", "bull_pennant", "bear_pennant", "inverted_cup_and_handle",
        "symmetrical_triangle", "rising_wedge", "falling_wedge"}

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

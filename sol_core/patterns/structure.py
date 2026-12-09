"""Structural validators: rule-based confirmation that a window really has the named figure.

DTW proposes candidates; these rules confirm multi-leg figures with explicit numbers that go into explanations.
Thresholds are module constants (documented, versioned via METHODOLOGY_VERSION).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

METHODOLOGY_VERSION = "2"  # v2: thresholds tightened from the human review of 65 real windows (C7)
MIN_BARS = 16


@dataclass(frozen=True)
class StructureCheck:
    name: str
    value: float
    threshold: str
    ok: bool


@dataclass(frozen=True)
class StructureResult:
    ok: bool | None
    checks: tuple[StructureCheck, ...] = ()


def _smooth(x: np.ndarray) -> np.ndarray:
    if len(x) < 3:
        return x
    k = np.ones(3) / 3
    return np.convolve(np.pad(x, 1, mode="edge"), k, mode="valid")


def _c(name: str, value: float, op: str, thr: float) -> StructureCheck:
    ok = value >= thr if op == ">=" else value <= thr
    return StructureCheck(name, round(float(value), 4), f"{op} {thr}", bool(ok))


def _seg(x: np.ndarray, a: float, b: float) -> np.ndarray:
    n = len(x)
    return x[int(a * n): max(int(a * n) + 1, int(b * n))]


def _double_bottom(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    i1 = int(np.argmin(x))
    gap = max(2, int(0.2 * n))
    mask = np.ones(n, bool)
    mask[max(0, i1 - gap): i1 + gap + 1] = False
    if not mask.any():
        return [_c("separation", 0.0, ">=", 0.2)]
    i2 = int(np.flatnonzero(mask)[np.argmin(x[mask])])
    a, b = sorted((i1, i2))
    low = max(x[a], x[b])
    peak = float(x[a: b + 1].max())
    return [
        _c("separation", (b - a) / n, ">=", 0.2),
        _c("bottoms_equal", abs(x[a] - x[b]) / min(x[a], x[b]), "<=", 0.04),
        _c("prior_decline", x[: a + 1].max() / x[a] - 1, ">=", 0.05),
        _c("neckline_rise", peak / low - 1, ">=", 0.05),
        _c("breakout", x[-1] / peak, ">=", 0.97),
    ]


def _pump_and_dump(x: np.ndarray) -> list[StructureCheck]:
    n, p = len(x), int(np.argmax(x))
    base = float(x[: p + 1].min())
    pump = x[p] / base - 1
    return [
        _c("peak_position", p / n, ">=", 0.15),
        _c("peak_not_at_end", p / n, "<=", 0.85),
        _c("pump", pump, ">=", 0.2),
        _c("dump", 1 - x[-1] / x[p], ">=", 0.15),
        _c("retrace_of_pump", (x[p] - x[-1]) / (x[p] - base) if x[p] > base else 0.0, ">=", 0.6),
    ]


def _leg_quality(x: np.ndarray, m: int) -> float:
    """Share of bars moving in the leg's direction (down before the bottom, up after it); min of the two legs."""
    d = np.diff(x)
    down, up = d[:m], d[m:]
    if len(down) < 2 or len(up) < 2:
        return 0.0
    return float(min(np.mean(down < 0), np.mean(up > 0)))


def _v_recovery(x: np.ndarray) -> list[StructureCheck]:
    n, m = len(x), int(np.argmin(x))
    top = float(x[: m + 1].max())
    near = float(np.mean(x <= x[m] * 1.02))
    return [
        _c("bottom_position_min", m / n, ">=", 0.35),
        _c("bottom_position_max", m / n, "<=", 0.65),
        _c("drop", 1 - x[m] / top, ">=", 0.15),
        _c("recovery_of_drop", (x[-1] - x[m]) / (top - x[m]) if top > x[m] else 0.0, ">=", 0.8),
        _c("sharp_bottom", near, "<=", 0.2),
        _c("legs_directional", _leg_quality(x, m), ">=", 0.65),
    ]


def _bull_flag(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    t = int(np.argmax(x[: max(2, int(0.6 * n))]))
    pole_base = float(x[: t + 1].min())
    pole = x[t] - pole_base
    flag = x[t:]
    flag_slope = float(np.polyfit(np.arange(len(flag), dtype=float), flag, 1)[0]) if len(flag) > 2 else 0.0
    return [
        _c("pole_rise", x[t] / pole_base - 1, ">=", 0.2),
        _c("pole_bars_share", (t - int(np.argmin(x[: t + 1]))) / n, "<=", 0.45),
        _c("flag_drift", flag_slope / x[t] * n, "<=", 0.02),
        _c("flag_length", (n - t) / n, ">=", 0.25),
        _c("flag_retrace", (x[t] - flag.min()) / pole if pole > 0 else 1.0, "<=", 0.5),
        _c("flag_not_new_high", flag.max() / x[t], "<=", 1.03),
    ]


def _cup_and_handle(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    left = float(_seg(x, 0, 0.25).max())
    right_seg = _seg(x, 0.6, 0.92)
    right = float(right_seg.max())
    mid = _seg(x, 0.2, 0.8)
    bottom = float(mid.min())
    bpos = (int(0.2 * n) + int(np.argmin(mid))) / n
    rim = min(left, right)
    handle = _seg(x, 0.85, 1.0)
    rim_idx = int(0.6 * n) + int(np.argmax(right_seg))
    handle_low_idx = int(0.85 * n) + int(np.argmin(handle))
    depth = rim - bottom
    broad = float(np.mean(mid <= bottom + 0.25 * depth)) if depth > 0 else 0.0
    return [
        _c("rounded_bottom", broad, ">=", 0.45),
        _c("handle_after_rim", float(handle_low_idx > rim_idx), ">=", 1.0),
        _c("rims_equal", abs(left - right) / left, "<=", 0.08),
        _c("cup_depth", 1 - bottom / rim, ">=", 0.1),
        _c("bottom_centered_min", bpos, ">=", 0.3),
        _c("bottom_centered_max", bpos, "<=", 0.6),
        _c("handle_dip", 1 - handle.min() / right, ">=", 0.01),
        _c("handle_shallow", (right - handle.min()) / (right - bottom) if right > bottom else 1.0, "<=", 0.5),
        _c("near_rim", x[-1] / right, ">=", 0.95),
    ]


def _breakout(x: np.ndarray) -> list[StructureCheck]:
    base = _seg(x, 0, 0.75)
    return [
        _c("base_range", (base.max() - base.min()) / base.mean(), "<=", 0.055),
        _c("breakout", x[-1] / base.max() - 1, ">=", 0.10),
    ]


def _rounded_top(x: np.ndarray) -> list[StructureCheck]:
    n, p = len(x), int(np.argmax(x))
    t = np.linspace(-1, 1, n)
    coef = np.polyfit(t, x, 2)
    fit = np.polyval(coef, t)
    ss_tot = float(((x - x.mean()) ** 2).sum())
    r2 = 1 - float(((x - fit) ** 2).sum()) / ss_tot if ss_tot > 0 else 0.0
    return [
        _c("dome_fit_r2", r2 if coef[0] < 0 else 0.0, ">=", 0.8),
        _c("peak_position_min", p / n, ">=", 0.3),
        _c("peak_position_max", p / n, "<=", 0.55),
        _c("rise", x[p] / x[0] - 1, ">=", 0.08),
        _c("fall", 1 - x[-1] / x[p], ">=", 0.08),
    ]


def _steady_uptrend(x: np.ndarray) -> list[StructureCheck]:
    t = np.arange(len(x), dtype=float)
    slope, intercept = np.polyfit(t, x, 1)
    fit = slope * t + intercept
    ss_res, ss_tot = float(((x - fit) ** 2).sum()), float(((x - x.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0.0
    return [_c("total_gain", x[-1] / x[0] - 1, ">=", 0.1), _c("trend_r2", r2, ">=", 0.93)]


def _accumulation(x: np.ndarray) -> list[StructureCheck]:
    head, rest = _seg(x, 0, 0.25), _seg(x, 0.3, 1.0)
    return [
        _c("prior_decline", 1 - rest.mean() / head.max(), ">=", 0.15),
        _c("range_tightness", (rest.max() - rest.min()) / rest.mean(), "<=", 0.10),
    ]


def _volume_spike(x: np.ndarray) -> list[StructureCheck]:
    base = float(np.median(_seg(x, 0, 0.75)))
    recent = float(_seg(x, 0.8, 1.0).mean())
    return [_c("spike_ratio", recent / base if base > 0 else 0.0, ">=", 3.0)]


VALIDATED: dict[str, Callable[[np.ndarray], list[StructureCheck]]] = {
    "double_bottom": _double_bottom,
    "cup_and_handle": _cup_and_handle,
    "bull_flag": _bull_flag,
    "accumulation_range": _accumulation,
    "breakout_after_consolidation": _breakout,
    "v_recovery": _v_recovery,
    "pump_and_dump": _pump_and_dump,
    "steady_uptrend": _steady_uptrend,
    "rounded_top": _rounded_top,
    "volume_spike": _volume_spike,
}


def validate_structure(template_id: str, window: np.ndarray) -> StructureResult:
    fn = VALIDATED.get(template_id)
    x = np.asarray(window, dtype=float)
    if fn is None or len(x) < MIN_BARS or np.isnan(x).any() or (x <= 0).any():
        return StructureResult(None)
    checks = tuple(fn(_smooth(x)))
    return StructureResult(all(c.ok for c in checks), checks)

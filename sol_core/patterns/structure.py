"""Structural validators: rule-based confirmation that a window really has the named figure.

DTW proposes candidates; these rules confirm multi-leg figures with explicit numbers that go into explanations.
Thresholds are module constants (documented, versioned via METHODOLOGY_VERSION).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

METHODOLOGY_VERSION = "3"  # v3: 14 classic chart patterns added (v0.1.1); v2: thresholds from the human review (C7)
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


# ---------------------------------------------------------------- v0.1.1 classic chart patterns
def _mirror(x: np.ndarray) -> np.ndarray:
    """Flip a positive series around its mid-range: bearish figures are validated as their bullish twins."""
    return x.max() + x.min() - x


def _troughs(x: np.ndarray, k: int, gap: float) -> list[int]:
    """Indices of the k lowest points that are at least gap*n apart (greedy), sorted by time."""
    n, out = len(x), []
    mask = np.ones(n, bool)
    g = max(2, int(gap * n))
    for _ in range(k):
        if not mask.any():
            break
        i = int(np.flatnonzero(mask)[np.argmin(x[mask])])
        out.append(i)
        mask[max(0, i - g): i + g + 1] = False
    return sorted(out)


def _triple_bottom(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    t = _troughs(x, 3, 0.13)
    if len(t) < 3:
        return [_c("three_lows", float(len(t)), ">=", 3)]
    lows = x[t]
    peaks = [float(x[t[0]: t[1] + 1].max()), float(x[t[1]: t[2] + 1].max())]
    return [
        _c("separation", min(t[1] - t[0], t[2] - t[1]) / n, ">=", 0.13),
        _c("lows_equal", (lows.max() - lows.min()) / lows.min(), "<=", 0.05),
        _c("prior_decline", x[: t[0] + 1].max() / lows[0] - 1, ">=", 0.05),
        _c("rebounds", min(peaks) / lows.max() - 1, ">=", 0.04),
        _c("breakout", x[-1] / max(peaks), ">=", 0.98),
    ]


def _inverse_hs(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    t = _troughs(x, 3, 0.13)
    if len(t) < 3:
        return [_c("three_lows", float(len(t)), ">=", 3)]
    ls, h, rs = t
    neck_l, neck_r = float(x[ls: h + 1].max()), float(x[h: rs + 1].max())
    sh = min(x[ls], x[rs])
    return [
        _c("head_position_min", h / n, ">=", 0.3),
        _c("head_position_max", h / n, "<=", 0.7),
        _c("head_below_shoulders", sh / x[h] - 1, ">=", 0.03),
        _c("shoulders_equal", abs(x[ls] - x[rs]) / sh, "<=", 0.06),
        _c("prior_decline", x[: ls + 1].max() / x[ls] - 1, ">=", 0.04),
        _c("neckline_above_shoulders", min(neck_l, neck_r) / max(x[ls], x[rs]) - 1, ">=", 0.03),
        _c("breakout", x[-1] / max(neck_l, neck_r), ">=", 0.98),
    ]


def _bull_rectangle(x: np.ndarray) -> list[StructureCheck]:
    pole, box, tail = _seg(x, 0, 0.25), _seg(x, 0.3, 0.86), _seg(x, 0.92, 1.0)
    t = np.arange(len(box), dtype=float)
    slope = float(np.polyfit(t, box, 1)[0]) * len(box) / box.mean()
    lo, hi = float(box.min()), float(box.max())
    band = hi - lo
    return [
        _c("prior_rise", box.mean() / pole.min() - 1, ">=", 0.08),
        _c("range_height", band / box.mean(), "<=", 0.12),
        _c("range_flat", abs(slope), "<=", 0.04),
        _c("touches_top", float(np.mean(box >= hi - 0.25 * band)), ">=", 0.1),
        _c("touches_bottom", float(np.mean(box <= lo + 0.25 * band)), ">=", 0.1),
        _c("breakout", float(tail.max()) / hi - 1, ">=", 0.03),
    ]


def _chunk_lines(x: np.ndarray, k: int = 6) -> tuple[float, float, float, float]:
    """Upper/lower trend-line slopes (chunk max / chunk min regressions, as a share of mean price per window) and
    the range of the first and last thirds."""
    chunks = np.array_split(x, k)
    t = np.linspace(0.0, 1.0, k)
    up = float(np.polyfit(t, [c.max() for c in chunks], 1)[0]) / x.mean()
    lo = float(np.polyfit(t, [c.min() for c in chunks], 1)[0]) / x.mean()
    third = max(2, len(x) // 3)
    first, last = x[:third], x[-third:]
    return up, lo, float(first.max() - first.min()), float(last.max() - last.min())


def _swings(x: np.ndarray) -> int:
    d = np.sign(np.diff(_smooth(_smooth(x))))
    d = d[d != 0]
    return int(np.sum(d[1:] != d[:-1]))


def _symmetrical_triangle(x: np.ndarray) -> list[StructureCheck]:
    up, lo, r0, r1 = _chunk_lines(x)
    return [
        _c("upper_falling", up, "<=", -0.03),
        _c("lower_rising", lo, ">=", 0.03),
        _c("contraction", r1 / r0 if r0 > 0 else 1.0, "<=", 0.6),
        _c("initial_swing", r0 / x.mean(), ">=", 0.08),
        _c("swings", float(_swings(x)), ">=", 4),
    ]


def _rising_wedge(x: np.ndarray) -> list[StructureCheck]:
    up, lo, r0, r1 = _chunk_lines(x)
    return [
        _c("upper_rising", up, ">=", 0.03),
        _c("lower_rising_faster", lo - up, ">=", 0.03),
        _c("contraction", r1 / r0 if r0 > 0 else 1.0, "<=", 0.75),
        _c("swings", float(_swings(x)), ">=", 4),
    ]


def _bull_pennant(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    t = int(np.argmax(x[: max(2, int(0.6 * n))]))
    base = float(x[: t + 1].min())
    pole = x[t] - base
    tri = x[t:]
    half = max(2, len(tri) // 2)
    r0, r1 = float(np.ptp(tri[:half])), float(np.ptp(tri[half:]))
    return [
        _c("pole_rise", x[t] / base - 1, ">=", 0.2),
        _c("pole_bars_share", (t - int(np.argmin(x[: t + 1]))) / n, "<=", 0.45),
        _c("pennant_length", (n - t) / n, ">=", 0.3),
        _c("pennant_retrace", (x[t] - tri.min()) / pole if pole > 0 else 1.0, "<=", 0.5),
        _c("pennant_not_new_high", tri.max() / x[t], "<=", 1.03),
        _c("contraction", r1 / r0 if r0 > 0 else 1.0, "<=", 0.6),
    ]


def _bear_flag(x: np.ndarray) -> list[StructureCheck]:
    n = len(x)
    t = int(np.argmin(x[: max(2, int(0.6 * n))]))
    top = float(x[: t + 1].max())
    pole = top - x[t]
    flag = x[t:]
    slope = float(np.polyfit(np.arange(len(flag), dtype=float), flag, 1)[0]) / x[t] * n if len(flag) > 2 else 0.0
    return [
        _c("pole_drop", 1 - x[t] / top, ">=", 0.15),
        _c("pole_bars_share", (t - int(np.argmax(x[: t + 1]))) / n, "<=", 0.45),
        _c("flag_rising", slope, ">=", 0.02),
        _c("flag_length", (n - t) / n, ">=", 0.25),
        _c("flag_retrace", (flag.max() - x[t]) / pole if pole > 0 else 1.0, "<=", 0.5),
        _c("flag_not_new_low", x[t] / flag.min(), "<=", 1.03),
    ]


def _mirrored(fn: Callable[[np.ndarray], list[StructureCheck]]) -> Callable[[np.ndarray], list[StructureCheck]]:
    return lambda x: fn(_mirror(x))


VALIDATED.update({
    "double_top": _mirrored(_double_bottom),
    "triple_bottom": _triple_bottom,
    "triple_top": _mirrored(_triple_bottom),
    "inverse_head_and_shoulders": _inverse_hs,
    "head_and_shoulders": _mirrored(_inverse_hs),
    "bull_rectangle": _bull_rectangle,
    "bear_rectangle": _mirrored(_bull_rectangle),
    "bear_flag": _bear_flag,
    "bull_pennant": _bull_pennant,
    "bear_pennant": _mirrored(_bull_pennant),
    "inverted_cup_and_handle": _mirrored(_cup_and_handle),
    "symmetrical_triangle": _symmetrical_triangle,
    "rising_wedge": _rising_wedge,
    "falling_wedge": _mirrored(_rising_wedge),
})


def validate_structure(template_id: str, window: np.ndarray) -> StructureResult:
    fn = VALIDATED.get(template_id)
    x = np.asarray(window, dtype=float)
    if fn is None or len(x) < MIN_BARS or np.isnan(x).any() or (x <= 0).any():
        return StructureResult(None)
    checks = tuple(fn(_smooth(x)))
    return StructureResult(all(c.ok for c in checks), checks)

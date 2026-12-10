"""Statistical helpers. None means 'not computable'."""

import numpy as np


def zscore_last(x: np.ndarray, lookback: int) -> float | None:
    x = np.asarray(x, dtype=np.float64)
    if len(x) < lookback + 1:
        return None
    hist = x[-lookback - 1 : -1]
    if np.isnan(hist).any() or np.isnan(x[-1]):
        return None
    sd = hist.std()
    if sd < 1e-12:
        return None
    return float((x[-1] - hist.mean()) / sd)


def percentile_rank(values: np.ndarray, v: float) -> float | None:
    vals = np.asarray(values, dtype=np.float64)
    vals = vals[~np.isnan(vals)]
    if len(vals) == 0 or v is None:
        return None
    return float((vals <= v).sum() / len(vals) * 100.0)


def max_drawdown_pct(close: np.ndarray) -> float | None:
    """Depth of the largest fall from a running peak, as a POSITIVE percent (25.0 = price fell 25% below its peak).

    Positive so that "max drawdown < 25%" maps to `lt 25` the way people and the LLM phrase it.
    """
    c = np.asarray(close, dtype=np.float64)
    c = c[~np.isnan(c)]
    if len(c) == 0 or (c <= 0).any():
        return None
    return float(max(0.0, (1.0 - c / np.maximum.accumulate(c)).max() * 100.0))


def volatility_pct(close: np.ndarray, lookback: int) -> float | None:
    c = np.asarray(close, dtype=np.float64)[-(lookback + 1) :]
    if len(c) < 3 or np.isnan(c).any() or (c <= 0).any():
        return None
    return float(np.diff(np.log(c)).std() * 100.0)


def linreg_slope(x: np.ndarray) -> float | None:
    y = np.asarray(x, dtype=np.float64)
    if len(y) < 2 or np.isnan(y).any():
        return None
    t = np.arange(len(y), dtype=np.float64)
    return float(np.polyfit(t, y, 1)[0])


def pct_change(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or a == 0 or np.isnan(a) or np.isnan(b):
        return None
    return float((b - a) / abs(a) * 100.0)

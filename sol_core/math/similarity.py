"""Shape similarity on z-normalized series.

similarity = clip(1 - d / (2*sqrt(n)), 0, 1) for DTW / Euclidean distances (1 = same shape, 0 = inverted);
pearson similarity = (1 + rho) / 2.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np

from sol_core.math.resample import resample, znorm

Algorithm = Literal["dtw", "euclidean", "pearson"]


def _window(n: int, band: float) -> int:
    return max(1, math.ceil(band * n))


def euclidean(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.sum((np.asarray(a) - np.asarray(b)) ** 2)))


def dtw_distance(a: np.ndarray, b: np.ndarray, band: float) -> float:
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    n = len(a)
    w = _window(n, band)
    prev = np.full(n + 1, np.inf)
    prev[0] = 0.0
    for i in range(1, n + 1):
        cur = np.full(n + 1, np.inf)
        lo, hi = max(1, i - w), min(n, i + w)
        for j in range(lo, hi + 1):
            cost = (a[i - 1] - b[j - 1]) ** 2
            cur[j] = cost + min(prev[j - 1], prev[j], cur[j - 1])
        prev = cur
    return float(math.sqrt(prev[n]))


def lb_keogh(query: np.ndarray, candidate: np.ndarray, band: float) -> float:
    q, c = np.asarray(query, dtype=np.float64), np.asarray(candidate, dtype=np.float64)
    n = len(q)
    w = _window(n, band)
    total = 0.0
    for i in range(n):
        seg = q[max(0, i - w) : min(n, i + w + 1)]
        u, low = seg.max(), seg.min()
        if c[i] > u:
            total += (c[i] - u) ** 2
        elif c[i] < low:
            total += (c[i] - low) ** 2
    return float(math.sqrt(total))


def similarity_from_distance(d: float, n: int) -> float:
    return float(min(1.0, max(0.0, 1.0 - d / (2.0 * math.sqrt(n)))))


def _prepare(query: np.ndarray, candidate: np.ndarray, invert: bool) -> tuple[np.ndarray, np.ndarray] | None:
    q, c = np.asarray(query, dtype=np.float64), np.asarray(candidate, dtype=np.float64)
    if len(q) < 2 or len(c) < 2 or np.isnan(q).any() or np.isnan(c).any():
        return None
    if len(c) != len(q):
        c = resample(c, len(q))
    if invert:
        q = -q
    return znorm(q), znorm(c)


def _score(zq: np.ndarray, zc: np.ndarray, algorithm: Algorithm, band: float) -> float:
    if not zq.any() or not zc.any():
        return 0.0
    n = len(zq)
    if algorithm == "pearson":
        rho = float(np.clip(np.mean(zq * zc), -1.0, 1.0))
        return (1.0 + rho) / 2.0
    d = euclidean(zq, zc) if algorithm == "euclidean" else dtw_distance(zq, zc, band)
    return similarity_from_distance(d, n)


def pattern_similarity(
    query: np.ndarray, candidate: np.ndarray, algorithm: Algorithm, band: float = 0.1, invert: bool = False
) -> float | None:
    prepared = _prepare(query, candidate, invert)
    if prepared is None:
        return None
    return _score(*prepared, algorithm, band)


def sliding_similarity(
    query: np.ndarray, series: np.ndarray, algorithm: Algorithm, band: float = 0.1, stride: int = 1
) -> np.ndarray:
    """Similarity of every window of len(query); element i is the window ending at len(query)-1 + i*stride."""
    q = np.asarray(query, dtype=np.float64)
    s = np.asarray(series, dtype=np.float64)
    m = len(q)
    if len(s) < m:
        return np.array([], dtype=np.float64)
    zq = znorm(q)
    out = []
    for start in range(0, len(s) - m + 1, stride):
        win = s[start : start + m]
        out.append(np.nan if np.isnan(win).any() else _score(zq, znorm(win), algorithm, band))
    return np.array(out, dtype=np.float64)

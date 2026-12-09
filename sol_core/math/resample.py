"""Series resampling and normalization."""

import numpy as np


def resample(x: np.ndarray, n: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if len(x) == n:
        return x.copy()
    if len(x) == 1:
        return np.full(n, x[0])
    src = np.linspace(0.0, 1.0, len(x))
    dst = np.linspace(0.0, 1.0, n)
    return np.interp(dst, src, x)


def znorm(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    sd = x.std()
    if not np.isfinite(sd) or sd < 1e-12:
        return np.zeros_like(x)
    return (x - x.mean()) / sd

"""Synthetic series for validating shape search: planted template instances and random-walk nulls."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from sol_core.math.resample import resample


def to_price(points: Sequence[float], base: float = 1.0, amplitude: float = 0.3) -> np.ndarray:
    """Min-max scale a template to a price path from `base` to `base*(1+amplitude)`."""
    p = np.asarray(points, dtype=float)
    rng = p.max() - p.min()
    unit = (p - p.min()) / rng if rng > 0 else np.zeros_like(p)
    return base * (1.0 + amplitude * unit)


def _warp(x: np.ndarray, n: int, strength: float, rng: np.random.Generator) -> np.ndarray:
    """Monotone random time warp: piecewise-linear speed changes of up to ±strength."""
    knots = 6
    speeds = 1.0 + rng.uniform(-strength, strength, size=knots)
    cum = np.concatenate([[0.0], np.cumsum(speeds)])
    cum /= cum[-1]
    t = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, knots + 1), cum)
    return np.interp(t, np.linspace(0, 1, len(x)), x)


def plant(points: Sequence[float], n: int, amplitude: float, noise: float, warp: float,
          rng: np.random.Generator, base: float = 1.0) -> np.ndarray:
    """A noisy, time-warped price instance of a template with `n` bars; noise is multiplicative (sigma per bar)."""
    clean = to_price(resample(np.asarray(points, dtype=float), max(n, 8)), base, amplitude)
    warped = _warp(clean, n, warp, rng) if warp > 0 else resample(clean, n)
    return warped * np.exp(rng.normal(0.0, noise, size=n))


def random_walk(n: int, rng: np.random.Generator, sigma: float = 0.02, base: float = 1.0) -> np.ndarray:
    return base * np.exp(np.cumsum(rng.normal(0.0, sigma, size=n)))

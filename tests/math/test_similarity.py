import numpy as np
import pytest

from sol_core.math.resample import znorm
from sol_core.math.similarity import (
    dtw_distance,
    euclidean,
    lb_keogh,
    pattern_similarity,
    similarity_from_distance,
    sliding_similarity,
)

X = np.sin(np.linspace(0, 6, 64))


def test_identical_is_one():
    assert pattern_similarity(X, X, "dtw") == pytest.approx(1.0)


def test_negated_is_zero_euclid():
    assert pattern_similarity(X, -X, "euclidean") == pytest.approx(0.0, abs=1e-9)


def test_pearson_mapping():
    assert pattern_similarity(X, -X, "pearson") == pytest.approx(0.0, abs=1e-9)


def test_scale_invariant():
    assert pattern_similarity(X, 5 * X + 3, "dtw") == pytest.approx(1.0)


def test_dtw_tolerates_shift():
    shifted = np.roll(X, 3)
    assert pattern_similarity(X, shifted, "dtw", band=0.1) > pattern_similarity(X, shifted, "euclidean")


def test_lb_keogh_is_lower_bound():
    rng = np.random.default_rng(0)
    for _ in range(50):
        a, b = znorm(rng.normal(size=64)), znorm(rng.normal(size=64))
        assert lb_keogh(a, b, 0.1) <= dtw_distance(a, b, 0.1) + 1e-9


def test_dtw_le_euclidean():
    rng = np.random.default_rng(1)
    a, b = znorm(rng.normal(size=64)), znorm(rng.normal(size=64))
    assert dtw_distance(a, b, 0.1) <= euclidean(a, b) + 1e-9


def test_similarity_from_distance_bounds():
    assert similarity_from_distance(0.0, 64) == 1.0 and similarity_from_distance(1e9, 64) == 0.0


def test_constant_series_similarity_zero():
    assert pattern_similarity(X, np.ones(64), "dtw") == 0.0


def test_similarity_nan_input_returns_none():
    c = X.copy()
    c[5] = np.nan
    assert pattern_similarity(X, c, "dtw") is None


def test_invert_matches_negated():
    assert pattern_similarity(X, -X, "dtw", invert=True) == pytest.approx(1.0)


def test_resamples_candidate():
    assert pattern_similarity(X, np.sin(np.linspace(0, 6, 128)), "dtw") > 0.99


def test_sliding_len():
    assert len(sliding_similarity(X[:16], X, "pearson")) == 64 - 16 + 1


def test_sliding_finds_exact_window():
    s = sliding_similarity(X[20:36], X, "euclidean")
    assert int(np.argmax(s)) == 20

import numpy as np
import pytest

from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library
from sol_core.patterns.synthetic import random_walk


@pytest.mark.parametrize("t", default_library().list(), ids=lambda t: t.id)
def test_threshold_rejects_95pct_of_random_walks(t):
    assert t.default_min_similarity >= 0.8
    rng = np.random.default_rng(99)  # different seed from calibration
    q = np.array(t.points)
    sims = [pattern_similarity(q, random_walk(64, rng, 0.02), "dtw", 0.1) for _ in range(300)]
    assert np.mean(np.array(sims) >= t.default_min_similarity) <= 0.07


def test_steady_uptrend_calibrated_above_floor():
    assert default_library().get("steady_uptrend").default_min_similarity == pytest.approx(0.87)

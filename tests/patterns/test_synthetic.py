import numpy as np

from sol_core.patterns.library import default_library
from sol_core.patterns.synthetic import plant, random_walk, to_price


def test_to_price_amplitude():
    p = to_price([0.0, 1.0, 0.5], base=10.0, amplitude=0.3)
    assert p.min() == 10.0 and abs(p.max() - 13.0) < 1e-9


def test_plant_length_and_positive():
    rng = np.random.default_rng(0)
    s = plant(default_library().get("double_bottom").points, n=80, amplitude=0.3, noise=0.01, warp=0.2, rng=rng)
    assert len(s) == 80 and (s > 0).all()


def test_plant_deterministic():
    pts = default_library().get("v_recovery").points
    a = plant(pts, 64, 0.3, 0.01, 0.2, np.random.default_rng(1))
    b = plant(pts, 64, 0.3, 0.01, 0.2, np.random.default_rng(1))
    assert np.array_equal(a, b)


def test_random_walk_positive():
    w = random_walk(200, np.random.default_rng(2))
    assert len(w) == 200 and (w > 0).all()

import numpy as np
import pytest

from sol_core.math.resample import resample, znorm
from sol_core.math.stats import linreg_slope, max_drawdown_pct, pct_change, percentile_rank, volatility_pct, zscore_last


def test_resample_endpoints():
    assert resample(np.array([0.0, 10.0]), 5).tolist() == [0.0, 2.5, 5.0, 7.5, 10.0]


def test_resample_same_length_identity():
    x = np.array([1.0, 3.0, 2.0])
    assert resample(x, 3).tolist() == [1.0, 3.0, 2.0]


def test_znorm_constant_zero():
    assert znorm(np.ones(5)).tolist() == [0.0] * 5


def test_znorm_unit_std():
    z = znorm(np.array([1.0, 2.0, 3.0, 4.0]))
    assert z.mean() == pytest.approx(0) and z.std() == pytest.approx(1)


def test_zscore_last_zero_std():
    assert zscore_last(np.array([1.0, 1.0, 1.0, 3.0]), 3) is None


def test_zscore_last_value():
    assert zscore_last(np.array([1.0, 3.0, 1.0, 3.0, 5.0]), 4) == pytest.approx(3.0)


def test_zscore_last_too_short():
    assert zscore_last(np.array([1.0, 2.0]), 4) is None


def test_percentile_rank():
    assert percentile_rank(np.array([1.0, 2.0, 3.0, 4.0, np.nan]), 2.0) == 50.0


def test_percentile_rank_empty():
    assert percentile_rank(np.array([np.nan]), 1.0) is None


def test_max_drawdown():
    assert max_drawdown_pct(np.array([100.0, 120.0, 60.0, 90.0])) == pytest.approx(-50.0)


def test_volatility_constant_zero():
    assert volatility_pct(np.ones(10), 5) == pytest.approx(0.0)


def test_linreg_slope():
    assert linreg_slope(np.array([1.0, 3.0, 5.0])) == pytest.approx(2.0)


def test_pct_change_zero_base():
    assert pct_change(0, 5) is None and pct_change(None, 5) is None and pct_change(100, 110) == pytest.approx(10.0)

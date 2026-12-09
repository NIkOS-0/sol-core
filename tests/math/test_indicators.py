import numpy as np
import pytest

from sol_core.math.indicators import atr, bollinger, ema, macd, roc, rsi, sma


def test_sma():
    assert np.allclose(sma(np.array([1.0, 2, 3, 4, 5]), 3), [np.nan, np.nan, 2, 3, 4], equal_nan=True)


def test_ema_seeded_by_sma():
    assert np.allclose(ema(np.array([1.0, 2, 3, 4, 5]), 3), [np.nan, np.nan, 2, 3, 4], equal_nan=True)


def test_rsi_up_is_100():
    assert rsi(np.arange(1.0, 30.0))[-1] == pytest.approx(100.0)


def test_rsi_down_is_0():
    assert rsi(np.arange(30.0, 1.0, -1))[-1] == pytest.approx(0.0)


def test_rsi_constant_is_50():
    assert rsi(np.ones(30))[-1] == pytest.approx(50.0)


def test_rsi_warmup_nan():
    r = rsi(np.arange(1.0, 30.0))
    assert np.isnan(r[:14]).all() and not np.isnan(r[14])


def test_roc():
    assert np.allclose(roc(np.array([100.0, 110.0, 121.0]), 1), [np.nan, 10.0, 10.0], equal_nan=True)


def test_bollinger_constant_zero_width():
    m, u, low = bollinger(np.ones(25))
    assert u[-1] == low[-1] == 1.0


def test_macd_hist_positive_in_uptrend():
    assert macd(np.linspace(1, 2, 60) ** 2)[2][-1] > 0


def test_atr_constant_range():
    h, lo, c = np.full(30, 11.0), np.full(30, 9.0), np.full(30, 10.0)
    assert atr(h, lo, c)[-1] == pytest.approx(2.0)


def test_short_series_all_nan():
    assert np.isnan(rsi(np.array([1.0, 2.0]))).all()
    assert np.isnan(sma(np.array([1.0]), 3)).all()

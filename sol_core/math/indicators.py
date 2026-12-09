"""Technical indicators. All outputs have the input length; warm-up values are NaN."""

import numpy as np


def _arr(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def sma(x, period: int) -> np.ndarray:
    x = _arr(x)
    out = np.full(len(x), np.nan)
    if len(x) < period:
        return out
    c = np.cumsum(np.insert(x, 0, 0.0))
    out[period - 1 :] = (c[period:] - c[:-period]) / period
    return out


def ema(x, period: int) -> np.ndarray:
    x = _arr(x)
    out = np.full(len(x), np.nan)
    if len(x) < period:
        return out
    alpha = 2.0 / (period + 1)
    out[period - 1] = x[:period].mean()
    for i in range(period, len(x)):
        out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
    return out


def _wilder(values: np.ndarray, period: int, start: int) -> np.ndarray:
    """Wilder smoothing; first value at index `start` is the mean of values[start-period+1 : start+1]."""
    out = np.full(len(values), np.nan)
    if len(values) <= start:
        return out
    out[start] = values[start - period + 1 : start + 1].mean()
    for i in range(start + 1, len(values)):
        out[i] = (out[i - 1] * (period - 1) + values[i]) / period
    return out


def rsi(close, period: int = 14) -> np.ndarray:
    c = _arr(close)
    out = np.full(len(c), np.nan)
    if len(c) <= period:
        return out
    d = np.diff(c, prepend=np.nan)
    gains, losses = np.where(d > 0, d, 0.0), np.where(d < 0, -d, 0.0)
    ag, al = _wilder(gains, period, period), _wilder(losses, period, period)
    for i in range(period, len(c)):
        g, lo = ag[i], al[i]
        if g == 0 and lo == 0:
            out[i] = 50.0
        elif lo == 0:
            out[i] = 100.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + g / lo)
    return out


def macd(close, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    c = _arr(close)
    line = ema(c, fast) - ema(c, slow)
    sig = np.full(len(c), np.nan)
    valid = np.where(~np.isnan(line))[0]
    if len(valid) >= signal:
        sig[valid[0] :] = ema(line[valid[0] :], signal)
    return line, sig, line - sig


def atr(high, low, close, period: int = 14) -> np.ndarray:
    h, lo, c = _arr(high), _arr(low), _arr(close)
    prev = np.concatenate([[np.nan], c[:-1]])
    tr = np.nanmax(np.vstack([h - lo, np.abs(h - prev), np.abs(lo - prev)]), axis=0)
    return _wilder(tr, period, period - 1)


def bollinger(close, period: int = 20, k: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    c = _arr(close)
    mid = sma(c, period)
    sd = np.full(len(c), np.nan)
    for i in range(period - 1, len(c)):
        sd[i] = c[i - period + 1 : i + 1].std()
    return mid, mid + k * sd, mid - k * sd


def roc(x, period: int) -> np.ndarray:
    x = _arr(x)
    out = np.full(len(x), np.nan)
    if len(x) > period:
        base = x[:-period]
        with np.errstate(divide="ignore", invalid="ignore"):
            out[period:] = np.where(base != 0, (x[period:] - base) / np.abs(base) * 100.0, np.nan)
    return out

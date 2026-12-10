"""Default metric catalog. Every metric returns MetricValue; missing data -> value None (never 0)."""

from __future__ import annotations

from collections.abc import Callable, Collection

import numpy as np

from sol_core.data.types import WINDOWS
from sol_core.errors import InvalidParams
from sol_core.math import indicators as ind
from sol_core.math.stats import max_drawdown_pct, percentile_rank, volatility_pct, zscore_last
from sol_core.metrics.registry import MetricContext, MetricDef, MetricRegistry, MetricValue, ParamSpec, Unit

HOURS = {"m5": 1 / 12, "h1": 1.0, "h6": 6.0, "h24": 24.0}
WINDOW_PARAM = ParamSpec("window", "window", "h24", choices=WINDOWS)
CONFIRMED_EXTRAS: tuple[str, ...] = ("holders_count", "top10_holders_pct", "gt_score")  # spike H3
NONNEGATIVE_UNITS = {"usd", "count", "hours", "ratio", "score"}
NONNEGATIVE_METRICS = {"max_drawdown_pct", "volatility_pct", "atr_pct", "bb_width", "top10_holders_pct",
                       "percentile_rank", "rsi"}
EXTRA_UNAVAILABLE = "not available on current CoinGecko plan (spike H1/H3)"
_PCT_CACHE: dict[tuple, np.ndarray] = {}


def _mv(ctx: MetricContext, value, unit: Unit, source: str = "coingecko", note: str | None = None) -> MetricValue:
    v = None if value is None else float(value)
    return MetricValue(v, unit, source, ctx.snapshot.as_of, note)


def _ratio(a, b) -> tuple[float | None, str | None]:
    if a is None or b is None:
        return None, None
    if b == 0:
        return None, "zero_denominator"
    return a / b, None


def _scalar(field: str, unit: Unit) -> Callable:
    return lambda ctx, p: _mv(ctx, getattr(ctx.snapshot, field), unit)


def _windowed(field: str, unit: Unit) -> Callable:
    return lambda ctx, p: _mv(ctx, getattr(ctx.snapshot, field)[p["window"]], unit)


def _relative_volume(ctx: MetricContext, p: dict) -> MetricValue:
    v = ctx.snapshot.volume_usd
    vw, vb = v[p["window"]], v[p["baseline"]]
    if vw is None or vb is None:
        return _mv(ctx, None, "ratio", "computed")
    n = HOURS[p["baseline"]] / HOURS[p["window"]]
    base = (vb - vw) / (n - 1)
    if base <= 0:
        return _mv(ctx, None, "ratio", "computed", "zero_denominator")
    return _mv(ctx, vw / base, "ratio", "computed")


def _validate_rv(p: dict) -> None:
    if HOURS[p["baseline"]] <= HOURS[p["window"]]:
        raise InvalidParams("relative_volume baseline must be longer than window")


def _ratio_metric(num: str, den: str) -> Callable:
    def f(ctx: MetricContext, p: dict) -> MetricValue:
        s = ctx.snapshot
        value, note = _ratio(getattr(s, num)[p["window"]], getattr(s, den)[p["window"]])
        return _mv(ctx, value, "ratio", "computed", note)
    return f


def _vol_to(field: str) -> Callable:
    def f(ctx: MetricContext, p: dict) -> MetricValue:
        value, note = _ratio(ctx.snapshot.volume_usd[p["window"]], getattr(ctx.snapshot, field))
        return _mv(ctx, value, "ratio", "computed", note)
    return f


def _pool_age(ctx: MetricContext, p: dict) -> MetricValue:
    s = ctx.snapshot
    if s.pool_created_at is None:
        return _mv(ctx, None, "hours", "computed")
    return _mv(ctx, (s.as_of - s.pool_created_at).total_seconds() / 3600, "hours", "computed")


def _token_field(field: str, unit: Unit) -> Callable:
    def f(ctx: MetricContext, p: dict) -> MetricValue:
        info = ctx.token_info()
        return MetricValue(None if info is None or getattr(info, field) is None else float(getattr(info, field)),
                           unit, "coingecko:token_info", info.as_of if info else None)
    return f


def default_registry(available_extras: Collection[str] = ()) -> MetricRegistry:
    reg = MetricRegistry()

    def add(id, label, unit, compute, params=(), source="coingecko", cost="free", desc="", validate=None, available=True,
            series=None):
        floor = 0.0 if unit in NONNEGATIVE_UNITS or id in NONNEGATIVE_METRICS else None
        reg.register(MetricDef(id=id, label=label, unit=unit, cost=cost, source=source, params=tuple(params),
                               description=desc or label, compute=compute, series=series, validate=validate,
                               available=available, unavailable_reason=None if available else EXTRA_UNAVAILABLE,
                               min_value=floor))

    add("price_usd", "Price", "usd", _scalar("price_usd", "usd"))
    add("market_cap_usd", "Market cap", "usd", _scalar("market_cap_usd", "usd"),
        desc="Market cap; null for unverified tokens. Never replaced by FDV.")
    add("fdv_usd", "Fully diluted valuation", "usd", _scalar("fdv_usd", "usd"))
    add("liquidity_usd", "Liquidity (pool reserves)", "usd", _scalar("liquidity_usd", "usd"))
    add("volume_usd", "Volume", "usd", _windowed("volume_usd", "usd"), [WINDOW_PARAM])
    add("price_change_pct", "Price change", "pct", _windowed("price_change_pct", "pct"), [WINDOW_PARAM])
    for f, label in (("buys", "Buy transactions"), ("sells", "Sell transactions"), ("buyers", "Unique buyers"), ("sellers", "Unique sellers")):
        add(f, label, "count", _windowed(f, "count"), [WINDOW_PARAM])
    add("pool_age_hours", "Pool age", "hours", _pool_age, source="computed")
    add("relative_volume", "Relative volume", "ratio", _relative_volume,
        [ParamSpec("window", "window", "h1", choices=WINDOWS), ParamSpec("baseline", "window", "h24", choices=("h1", "h6", "h24"))],
        source="computed", validate=_validate_rv,
        desc="Volume in window / average volume of the same length over the rest of the baseline period")
    h1 = ParamSpec("window", "window", "h1", choices=WINDOWS)
    add("buy_sell_count_ratio", "Buys / sells", "ratio", _ratio_metric("buys", "sells"), [h1], source="computed")
    add("buyer_seller_ratio", "Buyers / sellers", "ratio", _ratio_metric("buyers", "sellers"), [h1], source="computed")
    add("volume_to_mcap", "Volume / market cap", "ratio", _vol_to("market_cap_usd"), [WINDOW_PARAM], source="computed")
    add("volume_to_liquidity", "Volume / liquidity", "ratio", _vol_to("liquidity_usd"), [WINDOW_PARAM], source="computed")

    def _validate_pct(p: dict) -> None:
        inner = reg.get(p["metric"]) if p["metric"] in {d.id for d in reg.list()} else None
        if inner is None or inner.cost != "free" or inner.id == "percentile_rank":
            raise InvalidParams("percentile_rank requires a free snapshot metric")

    def _percentile(ctx: MetricContext, p: dict) -> MetricValue:
        inner = reg.get(p["metric"])
        ip = reg.validate_params(inner.id, {"window": p["window"]} if any(s.name == "window" for s in inner.params) else {})
        key = (id(ctx.universe), ctx.universe.as_of, inner.id, tuple(sorted(ip.items())))
        if key not in _PCT_CACHE:
            vals = [inner.compute(MetricContext(s, ctx.universe, ctx.provider), ip).value for s in ctx.universe.pools]
            if len(_PCT_CACHE) > 64:
                _PCT_CACHE.clear()
            _PCT_CACHE[key] = np.array([np.nan if v is None else v for v in vals], dtype=float)
        own = inner.compute(ctx, ip).value
        return _mv(ctx, None if own is None else percentile_rank(_PCT_CACHE[key], own), "pct", "computed")

    add("percentile_rank", "Percentile in universe", "pct", _percentile,
        [ParamSpec("metric", "metric", "volume_usd"), WINDOW_PARAM], source="computed", validate=_validate_pct)

    for mid, label, field, unit in (("holders_count", "Holders", "holders_count", "count"),
                                    ("top10_holders_pct", "Top-10 holders share", "top10_holders_pct", "pct"),
                                    ("gt_score", "GeckoTerminal score", "gt_score", "score")):
        add(mid, label, unit, _token_field(field, unit), cost="token_info", available=mid in available_extras)
    _register_series(add)
    return reg


OHLCV_LIMIT = 300
TF_PARAM = ParamSpec("tf", "timeframe", "15m", choices=("1m", "5m", "15m", "1h", "4h", "1d"))


def _period(default: int) -> ParamSpec:
    return ParamSpec("period", "int", default, min=2, max=200)


def _lookback(default: int) -> ParamSpec:
    return ParamSpec("lookback", "int", default, min=5, max=290)


def _last(arr: np.ndarray | None) -> float | None:
    if arr is None:
        return None
    a = np.asarray(arr, dtype=float)
    a = a[~np.isnan(a)]
    return float(a[-1]) if len(a) else None


def _series_fn(fn: Callable) -> Callable:
    def series(ctx: MetricContext, p: dict) -> np.ndarray | None:
        o = ctx.ohlcv(p["tf"], OHLCV_LIMIT)
        if o is None or len(o) == 0:
            return None
        return np.asarray(fn(o, p), dtype=float)
    return series


def _from_series(series: Callable, unit: Unit) -> Callable:
    def compute(ctx: MetricContext, p: dict) -> MetricValue:
        return MetricValue(_last(series(ctx, p)), unit, "computed", ctx.snapshot.as_of)
    return compute


def _scalar_ohlcv(fn: Callable, unit: Unit) -> Callable:
    def compute(ctx: MetricContext, p: dict) -> MetricValue:
        o = ctx.ohlcv(p["tf"], OHLCV_LIMIT)
        return MetricValue(None if o is None or len(o) == 0 else fn(o, p), unit, "computed", ctx.snapshot.as_of)
    return compute


def _register_series(add: Callable) -> None:
    specs = [
        ("rsi", "RSI", "index", lambda o, p: ind.rsi(o.close, p["period"]), [_period(14)]),
        ("ema", "EMA of close", "usd", lambda o, p: ind.ema(o.close, p["period"]), [_period(20)]),
        ("sma", "SMA of close", "usd", lambda o, p: ind.sma(o.close, p["period"]), [_period(20)]),
        ("macd_hist", "MACD histogram", "usd", lambda o, p: ind.macd(o.close)[2], []),
        ("atr_pct", "ATR % of price", "pct", lambda o, p: ind.atr(o.high, o.low, o.close, p["period"]) / o.close * 100, [_period(14)]),
        ("bb_width", "Bollinger band width %", "pct", lambda o, p: _bb_width(o.close, p["period"]), [_period(20)]),
        ("roc", "Rate of change", "pct", lambda o, p: ind.roc(o.close, p["period"]), [_period(12)]),
        ("price_close", "Close price", "usd", lambda o, p: o.close, []),
        ("volume_bar", "Bar volume", "usd", lambda o, p: o.volume, []),
    ]
    for mid, label, unit, fn, params in specs:
        add(mid, label, unit, _from_series(_series_fn(fn), unit), [TF_PARAM, *params], source="computed", cost="ohlcv",
            series=_series_fn(fn))
    add("zscore_volume", "Volume z-score", "index", _scalar_ohlcv(lambda o, p: zscore_last(o.volume, p["lookback"]), "index"),
        [TF_PARAM, _lookback(48)], source="computed", cost="ohlcv")
    add("max_drawdown_pct", "Max drawdown", "pct", _scalar_ohlcv(lambda o, p: max_drawdown_pct(o.close[-p["lookback"]:]), "pct"),
        [TF_PARAM, _lookback(96)], source="computed", cost="ohlcv",
        desc="Depth of the largest fall from a running peak over the last `lookback` bars, as a POSITIVE percent "
             "(25 = fell 25% below the peak; 0 = no drawdown). 'Max drawdown under 25%' -> lt 25.")
    add("volatility_pct", "Volatility (std of log returns)", "pct",
        _scalar_ohlcv(lambda o, p: volatility_pct(o.close, p["lookback"]), "pct"), [TF_PARAM, _lookback(96)], source="computed", cost="ohlcv")


def _bb_width(close: np.ndarray, period: int) -> np.ndarray:
    mid, up, lo = ind.bollinger(close, period)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(mid != 0, (up - lo) / mid * 100, np.nan)

"""Default metric catalog. Every metric returns MetricValue; missing data -> value None (never 0)."""

from __future__ import annotations

from collections.abc import Callable, Collection

import numpy as np

from sol_core.data.types import WINDOWS
from sol_core.errors import InvalidParams
from sol_core.math.stats import percentile_rank
from sol_core.metrics.registry import MetricContext, MetricDef, MetricRegistry, MetricValue, ParamSpec, Unit

HOURS = {"m5": 1 / 12, "h1": 1.0, "h6": 6.0, "h24": 24.0}
WINDOW_PARAM = ParamSpec("window", "window", "h24", choices=WINDOWS)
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

    def add(id, label, unit, compute, params=(), source="coingecko", cost="free", desc="", validate=None, available=True):
        reg.register(MetricDef(id=id, label=label, unit=unit, cost=cost, source=source, params=tuple(params),
                               description=desc or label, compute=compute, validate=validate, available=available,
                               unavailable_reason=None if available else EXTRA_UNAVAILABLE))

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
    return reg

"""Parsers for CoinGecko / GeckoTerminal on-chain JSON:API responses."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import numpy as np

from sol_core.data.types import WINDOWS, Ohlcv, PoolSnapshot, Timeframe, TokenInfo

_TF_MAP: dict[str, tuple[str, int]] = {
    "1m": ("minute", 1), "5m": ("minute", 5), "15m": ("minute", 15),
    "1h": ("hour", 1), "4h": ("hour", 4), "1d": ("day", 1),
}
# Numeric attributes kept in PoolSnapshot.extra when present (availability confirmed by spikes H1/H3).
_EXTRA_KEYS = ("gt_score", "holders_count", "top10_holders_pct", "locked_liquidity_percentage")


def to_float(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def to_int(v: Any) -> int | None:
    f = to_float(v)
    return int(f) if f is not None else None


def timeframe_to_cg(tf: Timeframe) -> tuple[str, int]:
    return _TF_MAP[tf]


def _strip_network(token_id: str | None) -> str:
    if not token_id:
        return ""
    return token_id.split("_", 1)[1] if token_id.startswith("solana_") else token_id


def _rel_id(item: dict, name: str) -> str | None:
    return ((item.get("relationships") or {}).get(name) or {}).get("data", {}).get("id")


def _parse_dt(v: Any) -> datetime | None:
    if not v or not isinstance(v, str):
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_pool(item: dict, as_of: datetime) -> PoolSnapshot:
    a = item.get("attributes") or {}
    name = a.get("name") or ""
    tx = a.get("transactions") or {}
    vol = a.get("volume_usd") or {}
    chg = a.get("price_change_percentage") or {}

    def txw(field: str) -> dict:
        return {w: to_int((tx.get(w) or {}).get(field)) for w in WINDOWS}

    return PoolSnapshot(
        pool_address=a.get("address") or _strip_network(item.get("id")),
        base_token_mint=_strip_network(_rel_id(item, "base_token")),
        quote_token_mint=_strip_network(_rel_id(item, "quote_token")),
        symbol=name.split(" / ")[0].strip() if name else "",
        name=name,
        dex=_rel_id(item, "dex") or "",
        price_usd=to_float(a.get("base_token_price_usd")),
        market_cap_usd=to_float(a.get("market_cap_usd")),
        fdv_usd=to_float(a.get("fdv_usd")),
        liquidity_usd=to_float(a.get("reserve_in_usd")),
        volume_usd={w: to_float(vol.get(w)) for w in WINDOWS},
        price_change_pct={w: to_float(chg.get(w)) for w in WINDOWS},
        buys=txw("buys"),
        sells=txw("sells"),
        buyers=txw("buyers"),
        sellers=txw("sellers"),
        pool_created_at=_parse_dt(a.get("pool_created_at")),
        as_of=as_of,
        extra={k: to_float(a[k]) for k in _EXTRA_KEYS if k in a},
    )


def parse_megafilter_page(payload: dict, as_of: datetime) -> list[PoolSnapshot]:
    return [_parse_pool(item, as_of) for item in payload.get("data") or [] if item.get("type", "pool") == "pool"]


def parse_ohlcv(payload: dict, pool_address: str, timeframe: Timeframe, as_of: datetime) -> Ohlcv:
    rows = ((payload.get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    by_ts: dict[int, list[float]] = {}
    for r in rows:
        if len(r) < 6:
            continue
        ts = to_int(r[0])
        if ts is None:
            continue
        by_ts[ts] = [to_float(x) if to_float(x) is not None else math.nan for x in r[1:6]]
    ts_sorted = sorted(by_ts)
    arr = np.array([by_ts[t] for t in ts_sorted], dtype=np.float64).reshape(-1, 5)
    return Ohlcv(
        pool_address=pool_address,
        timeframe=timeframe,
        ts=np.array(ts_sorted, dtype=np.int64),
        open=arr[:, 0].copy(), high=arr[:, 1].copy(), low=arr[:, 2].copy(),
        close=arr[:, 3].copy(), volume=arr[:, 4].copy(),
        as_of=as_of,
    )


def _yes_no(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, str) and v.lower() in ("yes", "no", "true", "false"):
        return v.lower() in ("yes", "true")
    return None


def parse_token_info(payload: dict, as_of: datetime) -> TokenInfo:
    a = (payload.get("data") or {}).get("attributes") or {}
    holders = a.get("holders") if isinstance(a.get("holders"), dict) else {}
    dist = holders.get("distribution_percentage") if isinstance(holders.get("distribution_percentage"), dict) else {}
    return TokenInfo(
        mint=a.get("address") or _strip_network((payload.get("data") or {}).get("id")),
        holders_count=to_int(holders.get("count")),
        top10_holders_pct=to_float(dist.get("top_10")),
        gt_score=to_float(a.get("gt_score")),
        is_honeypot=_yes_no(a.get("is_honeypot")),
        as_of=as_of,
    )

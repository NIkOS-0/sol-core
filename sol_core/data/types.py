"""Core market data types. FROZEN CONTRACT after gate G1 — see docs/contracts-changelog.md."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import numpy as np

Window = Literal["m5", "h1", "h6", "h24"]
WINDOWS: tuple[Window, ...] = ("m5", "h1", "h6", "h24")

Timeframe = Literal["1m", "5m", "15m", "1h", "4h", "1d"]
TIMEFRAME_SECONDS: dict[Timeframe, int] = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


@dataclass(frozen=True)
class PoolSnapshot:
    pool_address: str
    base_token_mint: str
    quote_token_mint: str
    symbol: str
    name: str
    dex: str
    price_usd: float | None
    market_cap_usd: float | None
    fdv_usd: float | None
    liquidity_usd: float | None
    volume_usd: Mapping[Window, float | None]
    price_change_pct: Mapping[Window, float | None]
    buys: Mapping[Window, int | None]
    sells: Mapping[Window, int | None]
    buyers: Mapping[Window, int | None]
    sellers: Mapping[Window, int | None]
    pool_created_at: datetime | None
    as_of: datetime
    extra: Mapping[str, float | None]


@dataclass(frozen=True)
class Universe:
    network: str
    as_of: datetime
    pools: tuple[PoolSnapshot, ...]
    source: str

    def by_address(self) -> dict[str, PoolSnapshot]:
        return {p.pool_address: p for p in self.pools}

    def filter(self, mints: Sequence[str] | None, pool_addresses: Sequence[str] | None) -> Universe:
        pools = self.pools
        if mints is not None:
            wanted = set(mints)
            pools = tuple(p for p in pools if p.base_token_mint in wanted)
        if pool_addresses is not None:
            wanted_pools = set(pool_addresses)
            pools = tuple(p for p in pools if p.pool_address in wanted_pools)
        return Universe(self.network, self.as_of, pools, self.source)


@dataclass(frozen=True)
class Ohlcv:
    pool_address: str
    timeframe: Timeframe
    ts: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    as_of: datetime

    def __len__(self) -> int:
        return int(self.ts.shape[0])


@dataclass(frozen=True)
class BudgetStatus:
    calls_today: int
    daily_budget: int
    reserve_fraction: float
    rpm_limit: int
    exhausted_background: bool
    exhausted_all: bool


@dataclass(frozen=True)
class TokenInfo:
    mint: str
    holders_count: int | None
    top10_holders_pct: float | None
    gt_score: float | None
    is_honeypot: bool | None
    as_of: datetime

"""Offline DataProvider backed by recorded CoinGecko responses."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sol_core.data.parsers import parse_megafilter_page, parse_ohlcv, parse_token_info
from sol_core.data.provider import Priority
from sol_core.data.regularize import regularize
from sol_core.data.types import BudgetStatus, Ohlcv, PoolSnapshot, Timeframe, TokenInfo, Universe


class FixtureProvider:
    """Layout: root/universe/page_*.json, root/ohlcv/{pool}_{timeframe}.json, root/token_info/{mint}.json, root/meta.json."""

    def __init__(self, root: Path | str, as_of: datetime | None = None):
        self.root = Path(root)
        self.as_of = as_of or self._meta_time()
        self.ohlcv_requests: list[tuple[str, str]] = []
        self.token_info_requests: list[str] = []
        self._universe: Universe | None = None

    def _meta_time(self) -> datetime:
        meta = self.root / "meta.json"
        if meta.exists():
            return datetime.fromisoformat(json.loads(meta.read_text())["recorded_at"])
        return datetime.now(UTC)

    def get_universe(self) -> Universe:
        if self._universe is None:
            pools: dict[str, PoolSnapshot] = {}
            pages = sorted((self.root / "universe").glob("page_*.json"), key=lambda p: int(p.stem.split("_")[1]))
            for page in pages:
                for snap in parse_megafilter_page(json.loads(page.read_text()), self.as_of):
                    pools.setdefault(snap.pool_address, snap)
            self._universe = Universe("solana", self.as_of, tuple(pools.values()), "fixtures:megafilter")
        return self._universe

    def get_ohlcv(
        self,
        pool_address: str,
        timeframe: Timeframe,
        limit: int = 300,
        before_ts: int | None = None,
        priority: Priority = "interactive",
    ) -> Ohlcv | None:
        self.ohlcv_requests.append((pool_address, timeframe))
        path = self.root / "ohlcv" / f"{pool_address}_{timeframe}.json"
        if not path.exists():
            return None
        o = regularize(parse_ohlcv(json.loads(path.read_text()), pool_address, timeframe, self.as_of))
        mask = o.ts < before_ts if before_ts is not None else slice(None)
        ts, op, hi, lo, cl, vo = (x[mask] for x in (o.ts, o.open, o.high, o.low, o.close, o.volume))
        return replace(o, ts=ts[-limit:], open=op[-limit:], high=hi[-limit:], low=lo[-limit:],
                       close=cl[-limit:], volume=vo[-limit:])

    def get_token_info(self, mint: str, priority: Priority = "interactive") -> TokenInfo | None:
        self.token_info_requests.append(mint)
        path = self.root / "token_info" / f"{mint}.json"
        if not path.exists():
            return None
        return parse_token_info(json.loads(path.read_text()), self.as_of)

    def budget_status(self) -> BudgetStatus:
        return BudgetStatus(0, 10**9, 0.2, 10**9, False, False)

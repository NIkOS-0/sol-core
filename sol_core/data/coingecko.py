"""Live CoinGecko Pro provider: HTTP client with budget control, cached universe and OHLCV."""

from __future__ import annotations

import logging
import math
import os
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime

import httpx

from sol_core.data.budget import BudgetGovernor
from sol_core.data.cache import SqliteCache
from sol_core.data.parsers import parse_megafilter_page, parse_ohlcv, parse_token_info, timeframe_to_cg
from sol_core.data.provider import Priority
from sol_core.data.regularize import regularize
from sol_core.data.types import TIMEFRAME_SECONDS, BudgetStatus, Ohlcv, PoolSnapshot, Timeframe, TokenInfo, Universe
from sol_core.errors import ProviderError, ScopeError, UniverseNotReady

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://pro-api.coingecko.com/api/v3"


class CoinGeckoClient:
    def __init__(
        self,
        api_key: str,
        budget: BudgetGovernor,
        base_url: str = DEFAULT_BASE_URL,
        http: httpx.Client | None = None,
        timeout_s: float = 15.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.budget = budget
        self.sleep = sleep
        self.http = http or httpx.Client(base_url=base_url, timeout=timeout_s)
        self.base_url = base_url.rstrip("/")
        self._headers = {"x-cg-pro-api-key": api_key, "accept": "application/json"}
        self.calls_made = 0

    def _once(self, path: str, params: dict | None, priority: Priority) -> httpx.Response:
        self.budget.acquire(priority)
        self.calls_made += 1
        try:
            return self.http.get(f"{self.base_url}{path}", params=params, headers=self._headers)
        except httpx.HTTPError as e:
            raise ProviderError(None, path, type(e).__name__) from None

    def get(self, path: str, params: dict | None = None, priority: Priority = "interactive") -> dict:
        r = self._once(path, params, priority)
        if r.status_code == 429:
            try:
                wait = float(r.headers.get("Retry-After", "1"))
            except ValueError:
                wait = 1.0
            self.sleep(min(wait, 5.0))
            r = self._once(path, params, priority)
        elif r.status_code >= 500:
            self.sleep(1.0)
            r = self._once(path, params, priority)
        if r.status_code != 200:
            raise ProviderError(r.status_code, path, r.text[:200])
        return r.json()


DEFAULT_MEGAFILTER_PARAMS: dict = {"networks": "solana", "sort": "h24_volume_usd_desc", "reserve_in_usd_min": 10000}
MEGAFILTER_PAGE_SIZE = 20  # fixed by the API (spike H1)
TOKEN_INFO_TTL_S = 3600


class CoinGeckoProvider:
    """DataProvider over the live CoinGecko Pro API. Universe refresh is explicit (called by the product scheduler)."""

    def __init__(
        self,
        client: CoinGeckoClient,
        cache: SqliteCache,
        universe_size: int = 300,
        min_liquidity_usd: float = 10000,
        megafilter_params: dict | None = None,
        max_pages: int | None = None,
    ):
        self.client, self.cache, self.universe_size = client, cache, universe_size
        params = dict(DEFAULT_MEGAFILTER_PARAMS if megafilter_params is None else megafilter_params)
        params["reserve_in_usd_min"] = int(min_liquidity_usd) if "reserve_in_usd_min" in params else params.get("reserve_in_usd_min")
        self.megafilter_params = {k: v for k, v in params.items() if v is not None}
        self.max_pages = max_pages or math.ceil(universe_size / MEGAFILTER_PAGE_SIZE)
        self.last_refresh_error: str | None = None
        self._universe: Universe | None = None

    def refresh_universe(self) -> Universe:
        now = datetime.now(UTC)
        pages: list[dict] = []
        try:
            count = 0
            for page in range(1, self.max_pages + 1):
                body = self.client.get("/onchain/pools/megafilter", {**self.megafilter_params, "page": page}, priority="background")
                if not body.get("data"):
                    break
                pages.append(body)
                count += len(body["data"])
                if count >= self.universe_size:
                    break
        except ScopeError as e:
            self.last_refresh_error = f"{type(e).__name__}: {e}"
            log.warning("universe refresh failed: %s", self.last_refresh_error)
            return self.get_universe()
        self._universe = self._build(pages, now)
        self.cache.set_json("universe:latest", {"as_of": now.isoformat(), "pages": pages}, ttl_s=86400)
        self.last_refresh_error = None
        return self._universe

    def _build(self, pages: list[dict], as_of: datetime) -> Universe:
        pools: dict[str, PoolSnapshot] = {}
        for body in pages:
            for snap in parse_megafilter_page(body, as_of):
                pools.setdefault(snap.pool_address, snap)
        return Universe("solana", as_of, tuple(list(pools.values())[: self.universe_size]), "coingecko:megafilter")

    def get_universe(self) -> Universe:
        if self._universe is None:
            stored = self.cache.get_json("universe:latest")
            if stored is None:
                raise UniverseNotReady("universe has not been loaded yet")
            self._universe = self._build(stored["pages"], datetime.fromisoformat(stored["as_of"]))
        return self._universe

    def get_ohlcv(
        self,
        pool_address: str,
        timeframe: Timeframe,
        limit: int = 300,
        before_ts: int | None = None,
        priority: Priority = "interactive",
    ) -> Ohlcv | None:
        key = f"ohlcv:{pool_address}:{timeframe}:{limit}:{before_ts}"
        payload = self.cache.get_json(key)
        if payload is None:
            name, agg = timeframe_to_cg(timeframe)
            params: dict = {"aggregate": agg, "limit": min(limit, 1000)}
            if before_ts is not None:
                params["before_timestamp"] = before_ts
            try:
                payload = self.client.get(f"/onchain/networks/solana/pools/{pool_address}/ohlcv/{name}", params, priority)
            except ProviderError as e:
                if e.status == 404:
                    return None
                raise
            self.cache.set_json(key, payload, ttl_s=TIMEFRAME_SECONDS[timeframe])
        return regularize(parse_ohlcv(payload, pool_address, timeframe, datetime.now(UTC)))

    def get_token_info(self, mint: str, priority: Priority = "interactive") -> TokenInfo | None:
        key = f"token_info:{mint}"
        payload = self.cache.get_json(key)
        if payload is None:
            try:
                payload = self.client.get(f"/onchain/networks/solana/tokens/{mint}/info", None, priority)
            except ProviderError as e:
                if e.status == 404:
                    return None
                raise
            self.cache.set_json(key, payload, ttl_s=TOKEN_INFO_TTL_S)
        return parse_token_info(payload, datetime.now(UTC))

    def budget_status(self) -> BudgetStatus:
        return self.client.budget.status()


def provider_from_env(env: Mapping[str, str] = os.environ) -> CoinGeckoProvider:
    cache = SqliteCache(env.get("CACHE_PATH", "./scope_cache.sqlite"))
    budget = BudgetGovernor(
        cache, rpm_limit=int(env.get("RPM_LIMIT", "450")), daily_budget=int(env.get("DAILY_CREDIT_BUDGET", "9000"))
    )
    client = CoinGeckoClient(env["COINGECKO_API_KEY"], budget, base_url=env.get("COINGECKO_BASE_URL", DEFAULT_BASE_URL))
    return CoinGeckoProvider(client, cache, universe_size=int(env.get("UNIVERSE_SIZE", "300")))

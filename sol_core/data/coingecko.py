"""Live CoinGecko Pro provider: HTTP client with budget control, cached universe and OHLCV."""

from __future__ import annotations

import time
from collections.abc import Callable

import httpx

from sol_core.data.budget import BudgetGovernor
from sol_core.data.provider import Priority
from sol_core.errors import ProviderError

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

"""Minimal CoinGecko Pro client for one-off scripts (spikes, fixture recording). Never prints the key."""

from __future__ import annotations

import os
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sol_core.config import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

BASE = os.environ.get("COINGECKO_BASE_URL", "https://pro-api.coingecko.com/api/v3")


class CG:
    def __init__(self) -> None:
        self.key = os.environ.get("COINGECKO_API_KEY", "")
        if not self.key:
            sys.exit("COINGECKO_API_KEY is not set (put it in your environment, never in files).")
        self.http = httpx.Client(base_url=BASE, headers={"x-cg-pro-api-key": self.key, "accept": "application/json"}, timeout=20)
        self.calls = 0

    def get(self, path: str, params: dict | None = None) -> tuple[int, dict | None, float]:
        t0 = time.perf_counter()
        r = self.http.get(path, params=params)
        self.calls += 1
        dt = time.perf_counter() - t0
        if r.status_code == 429:
            time.sleep(min(float(r.headers.get("Retry-After", "2")), 5))
            r = self.http.get(path, params=params)
            self.calls += 1
        try:
            body = r.json()
        except ValueError:
            body = None
        return r.status_code, body, dt

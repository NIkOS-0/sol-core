"""Credit and rate budget for the CoinGecko key: RPM sliding window + persistent daily credit counter (UTC)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime

from sol_core.data.cache import SqliteCache
from sol_core.data.provider import Priority
from sol_core.data.types import BudgetStatus
from sol_core.errors import BudgetExhausted


class BudgetGovernor:
    def __init__(
        self,
        cache: SqliteCache,
        rpm_limit: int = 450,
        daily_budget: int = 9000,
        reserve_fraction: float = 0.2,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        max_wait_s: float = 10.0,
    ):
        self.cache, self.rpm_limit, self.daily_budget = cache, rpm_limit, daily_budget
        self.reserve_fraction, self.clock, self.sleep, self.max_wait_s = reserve_fraction, clock, sleep, max_wait_s
        self._window: deque[float] = deque()
        self._lock = threading.Lock()

    def _day_key(self) -> str:
        return "credits:" + datetime.fromtimestamp(self.clock(), UTC).strftime("%Y-%m-%d")

    def _background_cap(self) -> int:
        return int(self.daily_budget * (1 - self.reserve_fraction))

    def acquire(self, priority: Priority = "interactive") -> None:
        with self._lock:
            used = self.cache.get_counter(self._day_key())
            cap = self.daily_budget if priority == "interactive" else self._background_cap()
            if used >= cap:
                raise BudgetExhausted(f"daily credit budget reached for {priority} calls ({used}/{cap})")
            now = self.clock()
            while self._window and now - self._window[0] >= 60:
                self._window.popleft()
            if len(self._window) >= self.rpm_limit:
                wait = 60 - (now - self._window[0])
                if wait > self.max_wait_s:
                    raise BudgetExhausted(f"rpm limit reached, would wait {wait:.1f}s")
                self.sleep(wait)
                now = self.clock()
                while self._window and now - self._window[0] >= 60:
                    self._window.popleft()
            self._window.append(now)
            self.cache.incr(self._day_key())

    def status(self) -> BudgetStatus:
        used = self.cache.get_counter(self._day_key())
        return BudgetStatus(
            calls_today=used,
            daily_budget=self.daily_budget,
            reserve_fraction=self.reserve_fraction,
            rpm_limit=self.rpm_limit,
            exhausted_background=used >= self._background_cap(),
            exhausted_all=used >= self.daily_budget,
        )

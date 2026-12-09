"""Data provider protocol. FROZEN CONTRACT after gate G1."""

from __future__ import annotations

from typing import Literal, Protocol

from sol_core.data.types import BudgetStatus, Ohlcv, Timeframe, TokenInfo, Universe

Priority = Literal["interactive", "background"]


class DataProvider(Protocol):
    def get_universe(self) -> Universe: ...

    def get_ohlcv(
        self,
        pool_address: str,
        timeframe: Timeframe,
        limit: int = 300,
        before_ts: int | None = None,
        priority: Priority = "interactive",
    ) -> Ohlcv | None: ...

    def get_token_info(self, mint: str, priority: Priority = "interactive") -> TokenInfo | None: ...

    def budget_status(self) -> BudgetStatus: ...

from datetime import UTC, datetime

import pytest

from sol_core.data.types import WINDOWS, PoolSnapshot

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def _win(values=None, cast=float):
    values = values or {}
    return {w: (cast(values[w]) if values.get(w) is not None else None) for w in WINDOWS}


def make_pool(addr: str, mint: str, **kw) -> PoolSnapshot:
    """Test helper: a PoolSnapshot with every window None unless given."""
    return PoolSnapshot(
        pool_address=addr,
        base_token_mint=mint,
        quote_token_mint=kw.get("quote_token_mint", "So11111111111111111111111111111111111111112"),
        symbol=kw.get("symbol", addr),
        name=kw.get("name", f"{addr} / SOL"),
        dex=kw.get("dex", "raydium"),
        price_usd=kw.get("price_usd", 1.0),
        market_cap_usd=kw.get("market_cap_usd"),
        fdv_usd=kw.get("fdv_usd"),
        liquidity_usd=kw.get("liquidity_usd", 100000.0),
        volume_usd=_win(kw.get("volume_usd")),
        price_change_pct=_win(kw.get("price_change_pct")),
        buys=_win(kw.get("buys"), int),
        sells=_win(kw.get("sells"), int),
        buyers=_win(kw.get("buyers"), int),
        sellers=_win(kw.get("sellers"), int),
        pool_created_at=kw.get("pool_created_at"),
        as_of=kw.get("as_of", NOW),
        extra=kw.get("extra", {}),
    )


@pytest.fixture
def now():
    return NOW

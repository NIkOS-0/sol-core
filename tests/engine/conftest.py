import pytest

from sol_core.data.types import BudgetStatus, Universe
from sol_core.metrics.catalog import default_registry
from sol_core.metrics.registry import MetricContext
from tests.conftest import NOW, make_pool


class NullProvider:
    def __init__(self, universe=None):
        self.universe = universe
        self.ohlcv_requests = []

    def get_universe(self):
        return self.universe

    def get_ohlcv(self, pool_address, timeframe, limit=300, before_ts=None, priority="interactive"):
        self.ohlcv_requests.append((pool_address, timeframe))
        return None

    def get_token_info(self, mint, priority="interactive"):
        return None

    def budget_status(self):
        return BudgetStatus(0, 10**9, 0.2, 10**9, False, False)


@pytest.fixture
def reg():
    return default_registry()


def ctx_for(pool):
    return MetricContext(pool, Universe("solana", NOW, (pool,), "t"), NullProvider())


@pytest.fixture
def ctx_liq_50k():
    return ctx_for(make_pool("P", "M", liquidity_usd=50000.0, price_usd=1.0))


@pytest.fixture
def ctx_no_mcap():
    return ctx_for(make_pool("P", "M", market_cap_usd=None))

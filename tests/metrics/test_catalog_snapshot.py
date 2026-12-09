import pytest

from sol_core.data.types import BudgetStatus, TokenInfo, Universe
from sol_core.errors import InvalidParams
from sol_core.metrics.catalog import default_registry
from sol_core.metrics.registry import MetricContext
from tests.conftest import NOW, make_pool


class NullProvider:
    def get_universe(self):
        raise NotImplementedError

    def get_ohlcv(self, *a, **k):
        return None

    def get_token_info(self, mint, priority="interactive"):
        if mint == "MH":
            return TokenInfo("MH", 5000, 33.3, 81.0, None, NOW)
        return None

    def budget_status(self):
        return BudgetStatus(0, 1, 0.2, 1, False, False)


def ev(metric_id, pool, universe=None, **params):
    reg = default_registry(available_extras={"holders_count", "top10_holders_pct", "gt_score"})
    p = reg.validate_params(metric_id, params)
    u = universe or Universe("solana", NOW, (pool,), "t")
    return reg.get(metric_id).compute(MetricContext(pool, u, NullProvider()), p).value


def test_relative_volume_h1_h24():
    assert ev("relative_volume", make_pool("P", "M", volume_usd={"h1": 9000, "h24": 32000})) == pytest.approx(9000 / ((32000 - 9000) / 23))


def test_relative_volume_m5_h1():
    assert ev("relative_volume", make_pool("P", "M", volume_usd={"m5": 100, "h1": 1200}), window="m5", baseline="h1") == pytest.approx(100 / (1100 / 11))


def test_relative_volume_zero_baseline():
    assert ev("relative_volume", make_pool("P", "M", volume_usd={"h1": 100, "h24": 100})) is None


def test_relative_volume_bad_pair():
    with pytest.raises(InvalidParams):
        default_registry().validate_params("relative_volume", {"window": "h24", "baseline": "h6"})


def test_volume_to_mcap_no_fdv_fallback():
    assert ev("volume_to_mcap", make_pool("P", "M", market_cap_usd=None, fdv_usd=1e6, volume_usd={"h24": 1e5})) is None


def test_buy_sell_ratio():
    assert ev("buy_sell_count_ratio", make_pool("P", "M", buys={"h1": 40}, sells={"h1": 20})) == 2.0


def test_buy_sell_zero_sells():
    assert ev("buy_sell_count_ratio", make_pool("P", "M", buys={"h1": 5}, sells={"h1": 0})) is None


def test_raw_window_metric():
    assert ev("buyers", make_pool("P", "M", buyers={"h6": 7}), window="h6") == 7


def test_pool_age_hours():
    from datetime import timedelta
    assert ev("pool_age_hours", make_pool("P", "M", pool_created_at=NOW - timedelta(hours=5))) == pytest.approx(5.0)


def test_extras_unavailable_by_default():
    assert default_registry().get("top10_holders_pct").available is False


def test_holders_from_token_info():
    assert ev("holders_count", make_pool("P", "MH")) == 5000 and ev("top10_holders_pct", make_pool("P", "MH")) == 33.3


def test_holders_cost_class():
    assert default_registry().get("holders_count").cost == "token_info"


def test_percentile_rank_cross_section():
    pools = tuple(make_pool(f"P{i}", f"M{i}", liquidity_usd=float(i)) for i in range(1, 5))
    u = Universe("solana", NOW, pools, "t")
    assert ev("percentile_rank", pools[1], universe=u, metric="liquidity_usd") == 50.0


def test_percentile_rank_rejects_expensive_inner():
    with pytest.raises(InvalidParams):
        default_registry().validate_params("percentile_rank", {"metric": "holders_count"})

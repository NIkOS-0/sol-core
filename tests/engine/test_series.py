from pathlib import Path

import numpy as np
import pytest

from sol_core.data.fixtures import FixtureProvider
from sol_core.data.types import BudgetStatus, Ohlcv, Universe
from sol_core.dsl.models import Condition, Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.engine.evaluate import evaluate_condition
from sol_core.errors import BudgetExhausted
from sol_core.metrics.catalog import default_registry
from sol_core.metrics.registry import MetricContext
from tests.conftest import NOW, make_pool

FIX = Path(__file__).resolve().parents[2] / "fixtures"


class SeriesProvider:
    def __init__(self, closes, universe=None, budget_after=None):
        self.closes, self.universe, self.budget_after, self.n = closes, universe, budget_after, 0
        self.ohlcv_requests = []

    def get_universe(self):
        return self.universe

    def get_ohlcv(self, pool_address, timeframe, limit=300, before_ts=None, priority="interactive"):
        self.n += 1
        if self.budget_after is not None and self.n > self.budget_after:
            raise BudgetExhausted("test")
        self.ohlcv_requests.append((pool_address, timeframe))
        c = np.asarray(self.closes[pool_address] if isinstance(self.closes, dict) else self.closes, dtype=float)
        ts = np.arange(len(c), dtype=np.int64) * 3600
        return Ohlcv(pool_address, timeframe, ts, c, c * 1.01, c * 0.99, c, np.ones(len(c)), NOW)

    def get_token_info(self, mint, priority="interactive"):
        return None

    def budget_status(self):
        return BudgetStatus(0, 1, 0.2, 1, False, False)


@pytest.fixture
def reg():
    return default_registry()


def ctx_series(closes):
    pool = make_pool("P", "M")
    return MetricContext(pool, Universe("solana", NOW, (pool,), "t"), SeriesProvider(closes))


def test_rsi_metric_uses_ohlcv(reg):
    ctx = ctx_series(np.arange(1.0, 60.0))
    assert reg.get("rsi").compute(ctx, reg.validate_params("rsi", {"tf": "1h"})).value == pytest.approx(100.0)
    assert ctx.ohlcv_calls == 1


def test_series_metrics_share_one_fetch(reg):
    ctx = ctx_series(np.linspace(1, 2, 300))
    for m in ("rsi", "ema", "sma", "macd_hist", "atr_pct", "bb_width", "roc", "zscore_volume", "max_drawdown_pct", "volatility_pct", "price_close", "volume_bar"):
        assert reg.get(m).cost == "ohlcv"
        reg.get(m).compute(ctx, reg.validate_params(m, {"tf": "1h"}))
    assert ctx.ohlcv_calls == 1


def test_crosses_above_within(reg):
    c = Condition(metric="price_close", op="crosses_above", value=10, params={"tf": "1h", "within_bars": 3})
    assert evaluate_condition(c, ctx_series([8, 9, 9.5, 10.5, 11]), reg, "f").status == "pass"


def test_crosses_above_too_old(reg):
    c = Condition(metric="price_close", op="crosses_above", value=10, params={"tf": "1h", "within_bars": 1})
    assert evaluate_condition(c, ctx_series([8, 10.5, 11, 12]), reg, "f").status == "fail"


def test_crosses_below(reg):
    c = Condition(metric="price_close", op="crosses_below", value=10, params={"tf": "1h"})
    assert evaluate_condition(c, ctx_series([12, 11, 9]), reg, "f").status == "pass"


def test_increasing(reg):
    c = Condition(metric="price_close", op="increasing", value=5, params={"tf": "1h", "bars": 3})
    r = evaluate_condition(c, ctx_series([100, 103, 106]), reg, "f")
    assert r.status == "pass" and r.actual == pytest.approx(6.0) and r.unit == "pct"


def test_decreasing(reg):
    c = Condition(metric="price_close", op="decreasing", params={"tf": "1h", "bars": 3})
    assert evaluate_condition(c, ctx_series([100, 99, 98]), reg, "f").status == "pass"


def test_series_op_on_snapshot_metric_unknown(reg):
    r = evaluate_condition(Condition(metric="liquidity_usd", op="increasing"), ctx_series([1, 2]), reg, "f")
    assert r.status == "unknown" and "series" in r.note


def test_insufficient_history_unknown(reg):
    c = Condition(metric="price_close", op="increasing", params={"tf": "1h", "bars": 12})
    assert evaluate_condition(c, ctx_series([1, 2, 3]), reg, "f").status == "unknown"


def test_ohlcv_fetch_cap_on_fixtures():
    prov = FixtureProvider(FIX)
    ex = SearchExecutor(default_registry(), prov, ohlcv_fetch_cap=5)
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [
        {"metric": "liquidity_usd", "op": "gte", "value": 10000}, {"metric": "rsi", "op": "lt", "value": 101, "params": {"tf": "1h"}}]}})
    r = ex.execute(q)
    assert len(set(prov.ohlcv_requests)) <= 5 and r.not_evaluated_budget > 0 and "coingecko:ohlcv" in r.data_sources


def test_budget_exhausted_partial_result():
    pools = tuple(make_pool(f"P{i}", f"M{i}") for i in range(6))
    prov = SeriesProvider(np.linspace(1, 2, 100), Universe("solana", NOW, pools, "t"), budget_after=3)
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "rsi", "op": "lt", "value": 101, "params": {"tf": "1h"}}]}})
    r = SearchExecutor(default_registry(), prov).execute(q)
    assert "budget_exhausted" in r.warnings and r.not_evaluated_budget == 3 and len(r.matches) == 3


def test_ranking_by_ohlcv_metric_respects_cap():
    pools = tuple(make_pool(f"P{i}", f"M{i}") for i in range(10))
    prov = SeriesProvider(np.linspace(1, 2, 100), Universe("solana", NOW, pools, "t"))
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 0}]},
                              "ranking": {"by": "rsi", "params": {"tf": "1h"}}})
    r = SearchExecutor(default_registry(), prov, ohlcv_fetch_cap=4).execute(q)
    assert prov.n <= 4 and len(r.matches) == 4 and r.not_evaluated_budget == 6


def test_max_drawdown_is_positive_depth_and_filters_correctly(reg):
    # Bug report 2026-12-10: SANTA had actual=-77.75 and passed "max_drawdown_pct lt 25".
    closes = [100.0] * 20 + list(np.linspace(100, 22.25, 40)) + [30.0] * 36
    ctx = ctx_series(closes)
    c = Condition(metric="max_drawdown_pct", op="lt", value=25, params={"tf": "15m", "lookback": 96})
    r = evaluate_condition(c, ctx, reg, "f")
    assert r.actual == pytest.approx(77.75) and r.status == "fail"
    c2 = Condition(metric="max_drawdown_pct", op="gt", value=50, params={"tf": "15m", "lookback": 96})
    assert evaluate_condition(c2, ctx_series(closes), reg, "f").status == "pass"


def test_max_drawdown_flat_series_is_zero(reg):
    r = reg.get("max_drawdown_pct").compute(ctx_series([5.0] * 100), reg.validate_params("max_drawdown_pct", {"tf": "15m"}))
    assert r.value == 0.0

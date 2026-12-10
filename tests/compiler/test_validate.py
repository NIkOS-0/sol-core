import pytest

from sol_core.compiler.validate import semantic_errors
from sol_core.dsl.models import Query
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library


@pytest.fixture
def reg():
    return default_registry()


@pytest.fixture
def lib():
    return default_library()


def q_op(metric, op, value=1.0, params=None):
    c = {"metric": metric, "op": op, "params": params or {}}
    if value is not None:
        c["value"] = value
    return Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [c]}})


def q_with(metric):
    return q_op(metric, "lt", 2000000)


def q_pattern(pid):
    return Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": pid}]})


def test_valid_spec(reg, lib):
    assert semantic_errors(q_with("market_cap_usd"), reg, lib, "market cap under 2M") == []


def test_unknown_metric_error(reg, lib):
    assert "unknown metric 'foo'" in semantic_errors(q_with("foo"), reg, lib, "foo")


def test_unavailable_metric_error(reg, lib):
    assert any("unavailable" in e for e in semantic_errors(q_with("top10_holders_pct"), reg, lib, "x"))


def test_bad_params(reg, lib):
    assert semantic_errors(q_op("relative_volume", "gt", 2, {"window": "h24", "baseline": "h6"}), reg, lib, "x")


def test_op_params_allowed(reg, lib):
    assert semantic_errors(q_op("rsi", "crosses_above", 30, {"tf": "1h", "within_bars": 2}), reg, lib, "x") == []


def test_fdv_without_mention_is_error(reg, lib):
    assert any("fdv_usd" in e for e in semantic_errors(q_with("fdv_usd"), reg, lib, "market cap under 2M"))


def test_fdv_with_mention_ok(reg, lib):
    assert semantic_errors(q_with("fdv_usd"), reg, lib, "FDV under 2M") == []


def test_series_op_on_snapshot_metric(reg, lib):
    assert semantic_errors(q_op("liquidity_usd", "increasing", None), reg, lib, "x")


def test_bad_library_id(reg, lib):
    assert semantic_errors(q_pattern("nope"), reg, lib, "x")


def test_bad_ranking(reg, lib):
    q = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "double_bottom"}], "ranking": {"by": "moon"}})
    assert any("ranking" in e for e in semantic_errors(q, reg, lib, "x"))


def test_negative_threshold_on_nonnegative_metric_is_error(reg, lib):
    q = q_op("max_drawdown_pct", "gt", -25, {"tf": "15m"})
    assert any("max_drawdown_pct" in e and "≥ 0" in e for e in semantic_errors(q, reg, lib, "drawdown under 25%"))


def test_negative_threshold_ok_for_signed_metric(reg, lib):
    assert semantic_errors(q_op("price_change_pct", "lt", -10, {"window": "h24"}), reg, lib, "fell 10%") == []

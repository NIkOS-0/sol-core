"""/search/execute must reject structurally invalid queries instead of silently returning 0 matches (or a 500)."""

from pathlib import Path

import pytest

from sol_core.data.fixtures import FixtureProvider
from sol_core.dsl.models import Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.errors import InvalidQuery
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library

FIX = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture
def ex():
    return SearchExecutor(default_registry(), FixtureProvider(FIX), default_library())


def analytics(cond: dict) -> Query:
    return Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [cond]}})


def test_unknown_metric_rejected(ex):
    with pytest.raises(InvalidQuery) as e:
        ex.execute(analytics({"metric": "bogus", "op": "gt", "value": 1}))
    assert e.value.errors == ["unknown metric 'bogus'"]


def test_bad_window_param_rejected(ex):
    with pytest.raises(InvalidQuery) as e:
        ex.execute(analytics({"metric": "volume_usd", "op": "gt", "value": 1, "params": {"window": "h99"}}))
    assert any(err.startswith("invalid params for 'volume_usd'") for err in e.value.errors)


def test_unknown_param_rejected(ex):
    with pytest.raises(InvalidQuery) as e:
        ex.execute(analytics({"metric": "rsi", "op": "gt", "value": 1, "params": {"foo": 1}}))
    assert any("'rsi'" in err for err in e.value.errors)


def test_unknown_library_pattern_rejected(ex):
    q = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "nope"}]})
    with pytest.raises(InvalidQuery) as e:
        ex.execute(q)
    assert e.value.errors == ["unknown pattern 'nope' (patterns[0])"]


def test_out_of_domain_threshold_still_runs_with_warning(ex):
    r = ex.execute(analytics({"metric": "max_drawdown_pct", "op": "gt", "value": -25, "params": {"tf": "1h", "lookback": 24}}))
    assert "threshold_out_of_domain:max_drawdown_pct" in r.warnings


def test_fdv_without_text_is_allowed_on_execute(ex):
    r = ex.execute(analytics({"metric": "fdv_usd", "op": "gt", "value": 1000}))
    assert r.stages[0].name == "universe"

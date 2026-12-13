from datetime import timedelta

from sol_core.data.types import Universe
from sol_core.dsl.models import Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.metrics.catalog import default_registry
from tests.conftest import NOW, make_pool
from tests.engine.conftest import NullProvider

Q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gt", "value": 1}]}})


def ex_at(age: timedelta, stale_after_s):
    u = Universe("solana", NOW - age, (make_pool("P", "M", liquidity_usd=50000.0),), "t")
    return SearchExecutor(default_registry(), NullProvider(u), stale_after_s=stale_after_s, clock=lambda: NOW)


def test_stale_universe_warns_with_age_in_minutes():
    assert "universe_stale:120m" in ex_at(timedelta(hours=2), 1800).execute(Q).warnings


def test_fresh_universe_no_warning():
    assert not [w for w in ex_at(timedelta(minutes=10), 1800).execute(Q).warnings if w.startswith("universe_stale")]


def test_staleness_check_off_by_default_in_executor():
    assert not [w for w in ex_at(timedelta(days=3), None).execute(Q).warnings if w.startswith("universe_stale")]

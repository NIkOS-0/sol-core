from pathlib import Path
from typing import get_args

import pytest

from sol_core.data.fixtures import FixtureProvider
from sol_core.data.types import Universe
from sol_core.dsl.models import Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.engine.ranking import analytics_match, data_coverage, final_score, sort_matches
from sol_core.engine.results import ConditionResult, StageName
from sol_core.metrics.catalog import default_registry
from tests.conftest import NOW, make_pool
from tests.dsl.examples import SPEC_EXAMPLE_QUERY
from tests.engine.conftest import NullProvider

FIX = Path(__file__).resolve().parents[2] / "fixtures"
GOOD_KW = dict(liquidity_usd=60000.0, market_cap_usd=1_000_000.0, volume_usd={"h1": 9000, "h24": 32000}, buys={"h1": 40}, sells={"h1": 20})


def ids(r):
    return [m.pool_address for m in r.matches]


@pytest.fixture
def executor_synth():
    pools = (
        make_pool("GOOD", "MG", **GOOD_KW),
        make_pool("LOWLIQ", "ML", **{**GOOD_KW, "liquidity_usd": 12000.0}),
        make_pool("NOMCAP", "MN", **{**GOOD_KW, "market_cap_usd": None, "fdv_usd": 500_000.0}),
        make_pool("NOPRICE", "MP", **{**GOOD_KW, "price_usd": None}),
    )
    return SearchExecutor(default_registry(), NullProvider(Universe("solana", NOW, pools, "t")))


@pytest.fixture
def fixture_executor():
    return SearchExecutor(default_registry(), FixtureProvider(FIX))


def test_hard_fail_excluded(executor_synth):
    r = executor_synth.execute(Query.model_validate(SPEC_EXAMPLE_QUERY))
    assert ids(r) == ["GOOD"]
    ex = {e.pool_address: e for e in r.exclusions_sample}
    assert ex["LOWLIQ"].stage == "hard_snapshot" and "liquidity_usd" in ex["LOWLIQ"].reason
    assert ex["NOPRICE"].stage == "data_available"


def test_missing_policy_exclude_vs_include(executor_synth):
    q = Query.model_validate(SPEC_EXAMPLE_QUERY)
    assert "NOMCAP" not in ids(executor_synth.execute(q))
    q2 = q.model_copy(update={"missing_data_policy": "include_unknown"})
    m = [m for m in executor_synth.execute(q2).matches if m.pool_address == "NOMCAP"][0]
    assert m.status == "match_with_unknowns" and m.data_coverage == pytest.approx(0.75)


def test_stages_complete_and_monotonic(executor_synth):
    r = executor_synth.execute(Query.model_validate(SPEC_EXAMPLE_QUERY))
    counts = [s.count for s in r.stages]
    assert [s.name for s in r.stages] == list(get_args(StageName)) and counts == sorted(counts, reverse=True)
    assert counts[0] == 4 and counts[-1] == 1


def test_universe_filter_unknown_mint_empty(executor_synth):
    q = Query.model_validate({**SPEC_EXAMPLE_QUERY, "universe_filter": {"mints": ["NOPE"]}})
    assert executor_synth.execute(q).matches == []


def test_universe_filter_restricts(executor_synth):
    q = Query.model_validate({**SPEC_EXAMPLE_QUERY, "universe_filter": {"mints": ["ML"]}})
    assert executor_synth.execute(q).stages[0].count == 1


def test_analytics_query_makes_no_ohlcv_calls(fixture_executor):
    r = fixture_executor.execute(Query.model_validate(SPEC_EXAMPLE_QUERY))
    assert r.calls_used == 0 and fixture_executor.provider.ohlcv_requests == []


def test_actual_values_match_snapshot(fixture_executor):
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 50000}]}})
    r = fixture_executor.execute(q)
    snap = fixture_executor.provider.get_universe().by_address()
    assert r.matches
    for m in r.matches:
        liq = [c for c in m.conditions if c.metric == "liquidity_usd"][0]
        assert liq.actual == snap[m.pool_address].liquidity_usd and liq.actual >= 50000
        assert m.key_metrics["liquidity_usd"] == snap[m.pool_address].liquidity_usd


def test_ranking_by_metric_desc(fixture_executor):
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 10000}]},
                              "ranking": {"by": "volume_usd", "params": {"window": "h24"}, "order": "desc"}, "limit": 10})
    vals = [m.rank_value for m in fixture_executor.execute(q).matches]
    assert len(vals) == 10 and vals == sorted(vals, reverse=True)


def test_limit(fixture_executor):
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 0}]}, "limit": 3})
    assert len(fixture_executor.execute(q).matches) == 3


# ---- Task 4: soft scoring and ranking


def cr(status, w=1.0, req=False):
    return ConditionResult(path="p", metric="m", params={}, op="gt", value=1, value2=None, actual=None, status=status,
                           required=req, weight=w, unit="usd", source="s", as_of=None)


def test_unknown_soft_excluded_from_score():
    assert analytics_match([cr("pass", 2), cr("fail", 1), cr("unknown", 5)]) == pytest.approx(2 / 3)


def test_required_ignored_in_score():
    assert analytics_match([cr("pass", req=True)]) is None


def test_final_score_weighted():
    assert final_score(0.5, 1.0, 0.9, 3.0) == pytest.approx((0.5 + 2.7) / 4)


def test_final_score_none():
    assert final_score(None, 0, None, 0) is None


def test_data_coverage_empty():
    assert data_coverage([], []) == 1.0


def test_none_sorted_last(executor_synth):
    r = executor_synth.execute(Query.model_validate({**SPEC_EXAMPLE_QUERY, "missing_data_policy": "include_unknown",
                                                     "ranking": {"by": "market_cap_usd", "order": "asc"}}))
    assert r.matches[-1].rank_value is None
    assert sort_matches(r.matches, "desc")[-1].rank_value is None


def test_pure_filter_fallback_warning(executor_synth):
    q = Query.model_validate({**SPEC_EXAMPLE_QUERY, "ranking": {"by": "final_score"}})
    assert "ranking_fallback_liquidity" in executor_synth.execute(q).warnings


def test_soft_conditions_score_and_do_not_exclude(executor_synth):
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [
        {"metric": "liquidity_usd", "op": "gte", "value": 10000},
        {"metric": "liquidity_usd", "op": "gte", "value": 50000, "required": False}]}})
    r = executor_synth.execute(q)
    scores = {m.pool_address: m.final_score for m in r.matches}
    assert scores["GOOD"] == 1.0 and scores["LOWLIQ"] == 0.0 and r.matches[0].pool_address != "LOWLIQ"


def test_out_of_domain_threshold_warns(executor_synth):
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [
        {"metric": "liquidity_usd", "op": "gt", "value": -5}]}})
    assert "threshold_out_of_domain:liquidity_usd" in executor_synth.execute(q).warnings

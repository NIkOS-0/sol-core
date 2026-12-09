import pytest
from pydantic import ValidationError

from sol_core.api.schemas import CompileRequest, CompileResult
from sol_core.dsl.models import Query
from sol_core.engine.results import Exclusion, Match, SearchResult, StageCount
from tests.conftest import NOW
from tests.dsl.examples import SPEC_EXAMPLE_QUERY

KEY_METRICS = {k: None for k in ("price_usd", "market_cap_usd", "fdv_usd", "liquidity_usd", "volume_usd_h24", "buys_h24", "sells_h24")}
EXCL = Exclusion(pool_address="P", symbol="S", stage="hard_snapshot", reason="r")


def base_match_kwargs(**over):
    kw = dict(pool_address="P", base_token_mint="M", symbol="S", name="S / SOL", dex="raydium", status="match",
              conditions=[], patterns=[], analytics_match=None, pattern_similarity=None, final_score=None,
              rank_value=None, data_coverage=1.0, key_metrics=dict(KEY_METRICS))
    kw.update(over)
    return kw


def base_result_kwargs(**over):
    kw = dict(query=Query.model_validate(SPEC_EXAMPLE_QUERY), matches=[], stages=[StageCount(name="universe", count=1)],
              exclusions_sample=[], not_evaluated_budget=0, warnings=[], as_of=NOW, universe_as_of=NOW,
              data_sources=["coingecko:megafilter"], calls_used=0, core_version="0.1.0.dev0")
    kw.update(over)
    return kw


def test_valid_result():
    SearchResult(**base_result_kwargs(matches=[Match(**base_match_kwargs())]))


def test_exclusions_sample_capped():
    with pytest.raises(ValidationError):
        SearchResult(**base_result_kwargs(exclusions_sample=[EXCL] * 21))


def test_match_key_metrics_keys_exact():
    with pytest.raises(ValidationError):
        Match(**base_match_kwargs(key_metrics={"price_usd": 1.0}))


def test_compile_request_min_length():
    with pytest.raises(ValidationError):
        CompileRequest(text="a")


def test_compile_result_allows_no_query():
    assert CompileResult(query=None, assumptions=[], unresolved=[], errors=["x"], model="m").query is None

import numpy as np
import pytest

from sol_core.data.types import Universe
from sol_core.dsl.models import Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.engine.patterns import candidate_series, resolve_pattern
from sol_core.math.resample import resample
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library
from tests.conftest import NOW, make_pool
from tests.engine.test_series import SeriesProvider

DB = np.array(default_library().get("double_bottom").points)
PATTERN_QUERY = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "double_bottom", "timeframe": "15m", "window_bars": 64}]})
HYBRID_QUERY = Query.model_validate({"mode": "hybrid",
    "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 0, "required": False}]},
    "patterns": [{"source": "library", "library_id": "double_bottom", "timeframe": "15m", "window_bars": 64, "min_similarity": 0.0}]})


def walk(seed, n=120):
    return 10 + np.cumsum(np.random.default_rng(seed).normal(size=n))


def executor(closes: dict, budget_after=None, **kw):
    pools = tuple(make_pool(a, f"M{a}", liquidity_usd=100000.0 - i) for i, a in enumerate(closes))
    prov = SeriesProvider(closes, Universe("solana", NOW, pools, "t"), budget_after=budget_after)
    return SearchExecutor(default_registry(), prov, patterns=default_library(), **kw)


def ids(r):
    return [m.pool_address for m in r.matches]


def test_identical_pattern_ranks_first():
    closes = {"A": walk(1), "TWIN": np.concatenate([walk(2, 56), resample(DB, 64) * 3 + 20]), "B": walk(3)}
    r = executor(closes).execute(PATTERN_QUERY)
    assert r.matches[0].pool_address == "TWIN" and r.matches[0].pattern_similarity == pytest.approx(1.0, abs=1e-6)
    p = r.matches[0].patterns[0]
    assert p.status == "pass" and len(p.query_series) == 64 and p.matched_end_ts == (120 - 1) * 3600


def test_prefilter_lossless():
    closes = {f"R{i}": walk(i) for i in range(25)}
    q = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "v_recovery", "min_similarity": 0.6}]})
    a = executor(closes).execute(q)
    b = executor(closes, prefilter=False).execute(q)
    assert ids(a) == ids(b)
    assert a.stages[6].count <= b.stages[6].count


def test_no_ohlcv_pattern_unknown_excluded():
    closes = {"OK": walk(1), "SHORT": walk(2, 20)}
    r = executor(closes).execute(PATTERN_QUERY)
    ex = {e.pool_address: e for e in r.exclusions_sample}
    assert "SHORT" in ex and "insufficient_history" in ex["SHORT"].reason


def test_budget_exhausted_partial_result():
    closes = {f"R{i}": walk(i) for i in range(6)}
    r = executor(closes, budget_after=3).execute(Query.model_validate({"mode": "pattern", "patterns": [
        {"source": "library", "library_id": "double_bottom", "min_similarity": 0.0}]}))
    assert "budget_exhausted" in r.warnings and r.not_evaluated_budget == 3


def test_hybrid_final_score():
    closes = {"A": walk(5)}
    m = executor(closes).execute(HYBRID_QUERY).matches[0]
    assert m.final_score == pytest.approx((1.0 + m.pattern_similarity) / 2)


def test_invert_finds_inverted_shape():
    closes = {"INV": np.concatenate([walk(2, 56), -resample(DB, 64) * 3 + 50])}
    q = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "double_bottom", "invert": True}]})
    assert executor(closes).execute(q).matches[0].pattern_similarity == pytest.approx(1.0, abs=1e-6)


def test_resolve_drawn_resamples():
    from sol_core.dsl.models import PatternSpec
    spec = PatternSpec(source="drawn", points=[0, 1, 0, 1, 0, 1, 0, 1], window_bars=32)
    assert len(resolve_pattern(spec, default_library(), None)) == 32


def test_candidate_series_insufficient():
    from sol_core.dsl.models import PatternSpec
    spec = PatternSpec(source="library", library_id="double_bottom", window_bars=64)
    prov = SeriesProvider(walk(1, 40))
    assert candidate_series(prov.get_ohlcv("P", "15m"), spec) is None

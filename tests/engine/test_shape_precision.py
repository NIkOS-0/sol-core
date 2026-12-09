import numpy as np

from sol_core.dsl.models import PatternSpec, Query
from sol_core.math.resample import resample
from sol_core.patterns.library import default_library
from sol_core.patterns.synthetic import random_walk, to_price
from tests.engine.test_cascade_patterns import executor

LIB = default_library()


def series_ending_with(tid, n_tail, amplitude=0.3, seed=1):
    head = random_walk(120, np.random.default_rng(seed), sigma=0.005)
    tail = to_price(resample(np.array(LIB.get(tid).points), n_tail), head[-1], amplitude)
    return np.concatenate([head, tail])


def q(tid, **kw):
    return Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": tid, "timeframe": "15m", **kw}]})


def test_structure_reported_for_library_patterns():
    r = executor({"DB": series_ending_with("double_bottom", 64)}).execute(q("double_bottom"))
    p = r.matches[0].patterns[0]
    assert p.structure_ok is True and any(c.name == "bottoms_equal" for c in p.structure)


def test_high_similarity_but_wrong_structure_fails():
    r = executor({"V": series_ending_with("v_recovery", 64)}).execute(q("double_bottom", min_similarity=0.0))
    assert r.matches == []
    assert any("structure" in e.reason for e in r.exclusions_sample)


def test_time_flex_finds_compressed_figure():
    closes = {"SHORT": series_ending_with("double_bottom", 48)}
    strict = executor(closes).execute(q("double_bottom", time_flex=0.0, min_similarity=0.0)).matches
    flex = executor(closes).execute(q("double_bottom", time_flex=0.3, min_similarity=0.0)).matches
    assert flex and flex[0].patterns[0].structure_ok is True
    assert not strict or strict[0].pattern_similarity < flex[0].pattern_similarity


def test_matched_window_reports_actual_length():
    r = executor({"SHORT": series_ending_with("double_bottom", 48)}).execute(q("double_bottom", time_flex=0.3, min_similarity=0.0))
    p = r.matches[0].patterns[0]
    assert (p.matched_end_ts - p.matched_start_ts) // 3600 + 1 in (45, 64, 83)


def test_default_threshold_from_template():
    spec = PatternSpec(source="library", library_id="double_bottom")
    assert "min_similarity" not in spec.model_fields_set
    from sol_core.engine.patterns import effective_min_similarity
    assert effective_min_similarity(spec, LIB) == LIB.get("double_bottom").default_min_similarity
    assert effective_min_similarity(PatternSpec(source="library", library_id="double_bottom", min_similarity=0.5), LIB) == 0.5


def test_drawn_pattern_has_no_structure():
    r = executor({"A": series_ending_with("double_bottom", 64)}).execute(Query.model_validate(
        {"mode": "pattern", "patterns": [{"source": "drawn", "points": list(LIB.get("double_bottom").points), "min_similarity": 0.0}]}))
    assert r.matches[0].patterns[0].structure_ok is None

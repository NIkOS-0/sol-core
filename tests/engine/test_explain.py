from sol_core.engine.explain import explain_condition, explain_match, format_value
from sol_core.engine.results import ConditionResult, Match, PatternResult


def cr(metric="liquidity_usd", actual=52000.0, value=50000.0, op="gte", status="pass", unit="usd", required=True, value2=None):
    return ConditionResult(path="p", metric=metric, params={}, op=op, value=value, value2=value2, actual=actual, status=status,
                           required=required, weight=1.0, unit=unit, source="coingecko", as_of=None)


def test_usd_format():
    assert format_value(52000, "usd") == "$52.0K" and format_value(1250000, "usd") == "$1.25M" and format_value(812, "usd") == "$812"


def test_small_usd_price():
    assert format_value(0.0000213, "usd") == "$0.0000213"


def test_other_units():
    assert format_value(12.345, "pct") == "12.3%" and format_value(3.04, "ratio") == "3.04×" and format_value(1204, "count") == "1,204"
    assert format_value(None, "usd") == "n/a"


def test_explain_pass():
    assert explain_condition(cr()) == "liquidity_usd = $52.0K ≥ $50.0K ✓"


def test_explain_fail():
    assert explain_condition(cr(actual=12000.0, status="fail")) == "liquidity_usd = $12.0K ≥ $50.0K ✗"


def test_explain_unknown():
    assert explain_condition(cr(metric="market_cap_usd", actual=None, status="unknown")) == "market_cap_usd = n/a (unknown)"


def test_explain_between():
    assert explain_condition(cr(op="between", value=1.0, value2=3.0, actual=2.0, unit="ratio")) == "liquidity_usd = 2.00× in [1.00×, 3.00×] ✓"


def test_explain_match_order():
    pr = PatternResult(index=0, similarity=0.912, status="pass", required=True, weight=1.0, algorithm="dtw", timeframe="15m",
                       query_series=[], matched_series=[], matched_start_ts=None, matched_end_ts=None)
    m = Match(pool_address="P", base_token_mint="M", symbol="S", name="S", dex="d", status="match",
              conditions=[cr(required=False), cr()], patterns=[pr], analytics_match=1.0, pattern_similarity=0.912,
              final_score=0.95, rank_value=0.95, data_coverage=1.0,
              key_metrics={k: None for k in ("price_usd", "market_cap_usd", "fdv_usd", "liquidity_usd", "volume_usd_h24", "buys_h24", "sells_h24")})
    lines = explain_match(m, pattern_names=["double_bottom"], min_similarity=[0.8])
    assert lines[0].startswith("liquidity_usd") and "(soft)" in lines[1] and lines[2] == "pattern double_bottom 15m: similarity 0.91 ≥ 0.80 ✓"


def test_exclusion_reason_formatted():
    from sol_core.engine.explain import exclusion_reason
    assert exclusion_reason([cr(metric="market_cap_usd", actual=13212600.0, value=2000000.0, op="lte", status="fail")]) == \
        "market_cap_usd = $13.21M fails ≤ $2.00M"


def _pr(structure_ok, checks):
    from sol_core.engine.results import StructureCheckOut
    return PatternResult(index=0, similarity=0.9, status="pass" if structure_ok else "fail", required=True, weight=1.0,
                         algorithm="dtw", timeframe="15m", query_series=[], matched_series=[], matched_start_ts=None,
                         matched_end_ts=None, structure_ok=structure_ok,
                         structure=[StructureCheckOut(name=n, value=v, threshold=t, ok=o) for n, v, t, o in checks])


def _m(pr):
    return Match(pool_address="P", base_token_mint="M", symbol="S", name="S", dex="d", status="match", conditions=[],
                 patterns=[pr], analytics_match=None, pattern_similarity=0.9, final_score=0.9, rank_value=0.9, data_coverage=1.0,
                 key_metrics={k: None for k in ("price_usd", "market_cap_usd", "fdv_usd", "liquidity_usd", "volume_usd_h24", "buys_h24", "sells_h24")})


def test_explain_structure_pass():
    lines = explain_match(_m(_pr(True, [("bottoms_equal", 0.006, "<= 0.04", True), ("neckline_rise", 0.15, ">= 0.05", True)])),
                          ["double_bottom"], [0.8])
    assert lines[-1] == "  structure ✓ bottoms_equal 0.006 (<= 0.04), neckline_rise 0.15 (>= 0.05)"


def test_explain_structure_fail_lists_failed_only():
    lines = explain_match(_m(_pr(False, [("bottoms_equal", 0.2, "<= 0.04", False), ("neckline_rise", 0.15, ">= 0.05", True)])),
                          ["double_bottom"], [0.8])
    assert lines[-1] == "  structure ✗ bottoms_equal 0.2 (<= 0.04)"

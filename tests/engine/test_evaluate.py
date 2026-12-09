import pytest

from sol_core.dsl.models import Condition, ConditionGroup
from sol_core.engine.evaluate import combine, evaluate_condition, evaluate_group, metric_cost


@pytest.mark.parametrize("op,sts,exp", [
    ("AND", ["pass", "unknown"], "unknown"), ("AND", ["fail", "unknown"], "fail"), ("AND", ["pass", "pass"], "pass"),
    ("OR", ["fail", "unknown"], "unknown"), ("OR", ["pass", "unknown"], "pass"), ("OR", ["fail", "fail"], "fail"),
    ("NOT", ["pass"], "fail"), ("NOT", ["unknown"], "unknown"), ("NOT", ["fail"], "pass")])
def test_combine(op, sts, exp):
    assert combine(op, sts) == exp


def test_between_inclusive(ctx_liq_50k, reg):
    r = evaluate_condition(Condition(metric="liquidity_usd", op="between", value=50000, value2=60000), ctx_liq_50k, reg, "f")
    assert r.status == "pass" and r.actual == 50000 and r.source == "coingecko" and r.unit == "usd"


@pytest.mark.parametrize("op,value,exp", [("gt", 50000, "fail"), ("gte", 50000, "pass"), ("lt", 50001, "pass"), ("lte", 49999, "fail")])
def test_comparisons(ctx_liq_50k, reg, op, value, exp):
    assert evaluate_condition(Condition(metric="liquidity_usd", op=op, value=value), ctx_liq_50k, reg, "f").status == exp


def test_missing_is_unknown_not_zero(ctx_no_mcap, reg):
    r = evaluate_condition(Condition(metric="market_cap_usd", op="lt", value=10), ctx_no_mcap, reg, "f")
    assert r.status == "unknown" and r.actual is None


def test_unavailable_metric_unknown_with_note(ctx_liq_50k, reg):
    r = evaluate_condition(Condition(metric="top10_holders_pct", op="lt", value=30), ctx_liq_50k, reg, "f")
    assert r.status == "unknown" and "not available" in r.note


def test_unknown_metric_unknown_with_note(ctx_liq_50k, reg):
    r = evaluate_condition(Condition(metric="nope", op="lt", value=30), ctx_liq_50k, reg, "f")
    assert r.status == "unknown" and "unknown metric" in r.note


def test_group_paths(ctx_liq_50k, reg):
    g = ConditionGroup(op="AND", items=[Condition(metric="liquidity_usd", op="gt", value=1),
                                        ConditionGroup(op="OR", items=[Condition(metric="price_usd", op="gt", value=0)])])
    status, leaves = evaluate_group(g, ctx_liq_50k, reg)
    assert status == "pass" and [x.path for x in leaves] == ["filters.items[0]", "filters.items[1].items[0]"]


def test_metric_cost(reg):
    g = ConditionGroup(op="OR", items=[Condition(metric="liquidity_usd", op="gt", value=1), Condition(metric="holders_count", op="gt", value=1)])
    assert metric_cost(g, reg) == "token_info" and metric_cost(Condition(metric="liquidity_usd", op="gt", value=1), reg) == "free"

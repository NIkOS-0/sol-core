import pytest
from pydantic import ValidationError

from sol_core.dsl.models import Condition, ConditionGroup, PatternSpec, Query
from sol_core.dsl.schema import query_json_schema
from tests.dsl.examples import SPEC_EXAMPLE_QUERY


def test_between_requires_ordered_bounds():
    with pytest.raises(ValidationError):
        Condition(metric="liquidity_usd", op="between", value=10, value2=5)


def test_gt_requires_value():
    with pytest.raises(ValidationError):
        Condition(metric="liquidity_usd", op="gt")


def test_increasing_allows_no_value():
    assert Condition(metric="price_close", op="increasing").value is None


def test_not_group_requires_single_item():
    c = Condition(metric="liquidity_usd", op="gt", value=1)
    with pytest.raises(ValidationError):
        ConditionGroup(op="NOT", items=[c, c])


def test_mode_analytics_rejects_patterns():
    with pytest.raises(ValidationError):
        Query(
            mode="analytics",
            filters=ConditionGroup(op="AND", items=[Condition(metric="liquidity_usd", op="gt", value=1)]),
            patterns=[PatternSpec(source="library", library_id="double_bottom")],
        )


def test_mode_pattern_requires_patterns():
    with pytest.raises(ValidationError):
        Query(mode="pattern")


def test_pattern_source_field_must_match():
    with pytest.raises(ValidationError):
        PatternSpec(source="drawn", library_id="double_bottom")


def test_extra_fields_forbidden():
    with pytest.raises(ValidationError):
        Condition(metric="liquidity_usd", op="gt", value=1, bogus=True)


def test_canonical_json_is_order_independent():
    a = Query.model_validate({"mode": "pattern", "patterns": [{"source": "library", "library_id": "double_bottom"}], "limit": 10})
    b = Query.model_validate({"limit": 10, "patterns": [{"library_id": "double_bottom", "source": "library"}], "mode": "pattern"})
    assert a.canonical_json() == b.canonical_json()


def test_nested_groups_roundtrip():
    q = Query.model_validate(SPEC_EXAMPLE_QUERY)
    assert Query.model_validate_json(q.model_dump_json()) == q


def test_nested_group_parses_discriminator():
    q = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [
        {"op": "OR", "items": [{"metric": "liquidity_usd", "op": "gt", "value": 1}]}]}})
    assert isinstance(q.filters.items[0], ConditionGroup)


def test_json_schema_has_query_title():
    assert query_json_schema()["title"] == "Query"

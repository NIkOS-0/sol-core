import json

import pytest

from sol_core.compiler.compiler import QueryCompiler
from sol_core.compiler.examples import EXAMPLES
from sol_core.compiler.llm import FakeLLMClient
from sol_core.errors import LLMUnavailable
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library

VALID_JSON = json.dumps(EXAMPLES[0]["output"])
UNRESOLVED_JSON = json.dumps(EXAMPLES[5]["output"])
FDV_JSON = json.dumps({"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
    {"metric": "fdv_usd", "op": "lt", "value": 2000000}]}}, "assumptions": [], "unresolved": []})


@pytest.fixture
def reg():
    return default_registry()


@pytest.fixture
def lib():
    return default_library()


def test_valid_first_try(reg, lib):
    r = QueryCompiler(reg, lib, FakeLLMClient([VALID_JSON])).compile("x")
    assert r.query and r.errors == [] and r.model == "fake"


def test_retry_then_ok(reg, lib):
    c = FakeLLMClient([FDV_JSON, VALID_JSON])
    r = QueryCompiler(reg, lib, c).compile("market cap under 2M")
    assert r.query and len(c.calls) == 2 and "previous output had errors" in c.calls[1][1]


def test_gives_up_after_retry(reg, lib):
    r = QueryCompiler(reg, lib, FakeLLMClient(["not json", "still not"])).compile("x")
    assert r.query is None and r.errors


def test_schema_violation_retried(reg, lib):
    bad = json.dumps({"query": {"mode": "analytics"}, "assumptions": []})
    r = QueryCompiler(reg, lib, FakeLLMClient([bad, VALID_JSON])).compile("x")
    assert r.query is not None


def test_unknown_concept_goes_to_unresolved(reg, lib):
    r = QueryCompiler(reg, lib, FakeLLMClient([UNRESOLVED_JSON])).compile("tokens with good social sentiment and liquidity > 50k")
    assert r.unresolved == ["social sentiment"] and r.query is not None


def test_llm_unavailable_propagates(reg, lib):
    with pytest.raises(LLMUnavailable):
        QueryCompiler(reg, lib, FakeLLMClient([])).compile("x")

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sol_core.api.deps import build_core_deps
from sol_core.api.router import build_core_router
from sol_core.compiler.examples import EXAMPLES
from sol_core.compiler.llm import FakeLLMClient
from sol_core.data.fixtures import FixtureProvider
from sol_core.errors import UniverseNotReady
from tests.dsl.examples import SPEC_EXAMPLE_QUERY

FIX = Path(__file__).resolve().parents[2] / "fixtures"


def make_client(provider=None, llm=None) -> TestClient:
    app = FastAPI()
    app.include_router(build_core_router(build_core_deps(provider or FixtureProvider(FIX), llm, stale_after_s=None)), prefix="/api/v1")
    return TestClient(app)


class NotReady(FixtureProvider):
    def get_universe(self):
        raise UniverseNotReady("x")


@pytest.fixture
def client():
    return make_client(llm=FakeLLMClient([json.dumps(EXAMPLES[0]["output"])]))


def test_execute_spec_example(client):
    r = client.post("/api/v1/search/execute", json={"query": SPEC_EXAMPLE_QUERY})
    assert r.status_code == 200 and len(r.json()["stages"]) == 9


def test_execute_invalid_query_422(client):
    assert client.post("/api/v1/search/execute", json={"query": {"mode": "analytics"}}).status_code == 422


def test_compile_ok(client):
    r = client.post("/api/v1/search/compile", json={"text": "liquidity over 50k"})
    assert r.status_code == 200 and r.json()["query"]["mode"] == "analytics"


def test_compile_garbage_returns_errors():
    c = make_client(llm=FakeLLMClient(["nope", "nope"]))
    r = c.post("/api/v1/search/compile", json={"text": "asdf"})
    assert r.status_code == 200 and r.json()["errors"] and r.json()["query"] is None


def test_llm_down_compile_503_execute_ok():
    c = make_client(llm=FakeLLMClient([]))
    r = c.post("/api/v1/search/compile", json={"text": "rsi below 30"})
    assert r.status_code == 503 and r.json()["detail"] == "llm_unavailable"
    assert c.post("/api/v1/search/execute", json={"query": SPEC_EXAMPLE_QUERY}).status_code == 200


def test_no_llm_configured_503():
    assert make_client(llm=None).post("/api/v1/search/compile", json={"text": "rsi below 30"}).status_code == 503


def test_universe_not_ready_503():
    c = make_client(provider=NotReady(FIX))
    r = c.post("/api/v1/search/execute", json={"query": SPEC_EXAMPLE_QUERY})
    assert r.status_code == 503 and r.json()["detail"] == "universe_not_ready"
    assert c.get("/api/v1/health").json()["status"] == "degraded"


def test_health_ok(client):
    h = client.get("/api/v1/health").json()
    assert h["status"] == "ok" and h["universe_size"] == 100 and "calls_today" in h["budget"]


def test_metrics_catalog(client):
    cat = client.get("/api/v1/metrics").json()
    assert any(m["id"] == "relative_volume" for m in cat)
    assert [m for m in cat if m["id"] == "holders_count"][0]["available"] is True


def test_patterns(client):
    assert len(client.get("/api/v1/patterns").json()) == 24


def test_pool_detail_with_ohlcv(client):
    addr = "HktfL7iwGKT5QHjywQkcDnZXScoh811k7akrMZJkCcEF"
    d = client.get(f"/api/v1/pools/{addr}", params={"tf": "1h"}).json()
    assert d["snapshot"]["pool_address"] == addr and len(d["ohlcv"]["close"]) > 100


def test_pool_404(client):
    assert client.get("/api/v1/pools/NOPE").status_code == 404


def test_patterns_expose_status(client):
    pats = {p["id"]: p for p in client.get("/api/v1/patterns").json()}
    assert pats["double_bottom"]["status"] == "beta" and pats["volume_spike"]["review"] == "7/8"


def test_execute_semantic_errors_422(client):
    q = {"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "bogus", "op": "gt", "value": 1}]}}
    r = client.post("/api/v1/search/execute", json={"query": q})
    assert r.status_code == 422
    assert r.json()["detail"] == {"error": "invalid_query", "errors": ["unknown metric 'bogus'"]}


def test_execute_unknown_pattern_422_not_500(client):
    q = {"mode": "pattern", "patterns": [{"source": "library", "library_id": "nope"}]}
    r = client.post("/api/v1/search/execute", json={"query": q})
    assert r.status_code == 422 and r.json()["detail"]["errors"] == ["unknown pattern 'nope' (patterns[0])"]


def test_health_reports_universe_age_and_degrades_when_stale():
    app = FastAPI()
    app.include_router(build_core_router(build_core_deps(FixtureProvider(FIX), None, stale_after_s=1800)), prefix="/api/v1")
    body = TestClient(app).get("/api/v1/health").json()
    assert body["universe_age_s"] > 1800 and body["status"] == "degraded"

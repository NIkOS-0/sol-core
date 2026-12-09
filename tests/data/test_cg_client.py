import httpx
import pytest

from sol_core.data.budget import BudgetGovernor
from sol_core.data.cache import SqliteCache
from sol_core.data.coingecko import CoinGeckoClient
from sol_core.errors import BudgetExhausted, ProviderError

BASE = "https://pro-api.coingecko.com/api/v3"


@pytest.fixture
def gov(tmp_path):
    return BudgetGovernor(SqliteCache(tmp_path / "c.db"), daily_budget=100)


@pytest.fixture
def client(gov):
    return CoinGeckoClient("K", gov, sleep=lambda s: None)


def test_sends_header_not_query(respx_mock, client):
    route = respx_mock.get(f"{BASE}/onchain/networks").respond(200, json={"data": []})
    client.get("/onchain/networks")
    req = route.calls.last.request
    assert req.headers["x-cg-pro-api-key"] == "K" and "K" not in str(req.url)


def test_429_retry_counts_two_calls(respx_mock, client, gov):
    respx_mock.get(f"{BASE}/x").mock(side_effect=[httpx.Response(429, headers={"Retry-After": "2"}), httpx.Response(200, json={})])
    client.get("/x")
    assert gov.status().calls_today == 2 and client.calls_made == 2


def test_5xx_retry_once_then_error(respx_mock, client):
    respx_mock.get(f"{BASE}/x").mock(side_effect=[httpx.Response(502), httpx.Response(503)])
    with pytest.raises(ProviderError) as e:
        client.get("/x")
    assert e.value.status == 503


def test_404_raises_provider_error(respx_mock, client):
    respx_mock.get(f"{BASE}/x").respond(404)
    with pytest.raises(ProviderError) as e:
        client.get("/x")
    assert e.value.status == 404


def test_network_error_is_provider_error(respx_mock, client):
    respx_mock.get(f"{BASE}/x").mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(ProviderError):
        client.get("/x")


def test_budget_checked_before_call(respx_mock, tmp_path):
    g = BudgetGovernor(SqliteCache(tmp_path / "c.db"), daily_budget=1)
    c = CoinGeckoClient("K", g)
    route = respx_mock.get(f"{BASE}/x").respond(200, json={})
    c.get("/x")
    with pytest.raises(BudgetExhausted):
        c.get("/x")
    assert route.call_count == 1

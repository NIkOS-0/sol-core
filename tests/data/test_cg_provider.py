import json
from pathlib import Path

import httpx
import pytest

from sol_core.data.budget import BudgetGovernor
from sol_core.data.cache import SqliteCache
from sol_core.data.coingecko import CoinGeckoClient, CoinGeckoProvider, provider_from_env
from sol_core.errors import UniverseNotReady

BASE = "https://pro-api.coingecko.com/api/v3"
MEGA = f"{BASE}/onchain/pools/megafilter"
OHLCV_1H = f"{BASE}/onchain/networks/solana/pools/P1/ohlcv/hour"
INFO = f"{BASE}/onchain/networks/solana/tokens/M1/info"
PAY = Path(__file__).parent / "payloads"
PAGE_2_POOLS = json.loads((PAY / "megafilter_min.json").read_text())
EMPTY_PAGE = {"data": []}
OHLCV_PAYLOAD = json.loads((PAY / "ohlcv_min.json").read_text())


def ok(body):
    return httpx.Response(200, json=body)


def make_provider(tmp_path, **kw):
    cache = SqliteCache(tmp_path / "c.db")
    gov = BudgetGovernor(cache, daily_budget=1000)
    return CoinGeckoProvider(CoinGeckoClient("K", gov, sleep=lambda s: None), cache, **kw)


@pytest.fixture
def provider(tmp_path):
    return make_provider(tmp_path)


def test_refresh_stops_on_empty_page(respx_mock, provider):
    respx_mock.get(MEGA).mock(side_effect=[ok(PAGE_2_POOLS), ok(EMPTY_PAGE)])
    assert len(provider.refresh_universe().pools) == 2


def test_refresh_uses_decided_params(respx_mock, provider):
    route = respx_mock.get(MEGA).mock(side_effect=[ok(EMPTY_PAGE)])
    provider.refresh_universe()
    q = dict(route.calls.last.request.url.params)
    assert q["networks"] == "solana" and q["sort"] == "h24_volume_usd_desc" and q["reserve_in_usd_min"] == "10000" and q["page"] == "1"


def test_refresh_stops_at_universe_size(respx_mock, tmp_path):
    p = make_provider(tmp_path, universe_size=2)
    route = respx_mock.get(MEGA).mock(return_value=ok(PAGE_2_POOLS))
    p.refresh_universe()
    assert route.call_count == 1


def test_refresh_failure_keeps_previous_universe(respx_mock, provider):
    respx_mock.get(MEGA).mock(side_effect=[ok(PAGE_2_POOLS), ok(EMPTY_PAGE), httpx.ConnectError("x")])
    provider.refresh_universe()
    u = provider.refresh_universe()
    assert len(u.pools) == 2 and provider.last_refresh_error


def test_universe_survives_restart(respx_mock, tmp_path):
    respx_mock.get(MEGA).mock(side_effect=[ok(PAGE_2_POOLS), ok(EMPTY_PAGE)])
    make_provider(tmp_path).refresh_universe()
    assert len(make_provider(tmp_path).get_universe().pools) == 2


def test_ohlcv_cached_within_bar(respx_mock, provider):
    r = respx_mock.get(OHLCV_1H).respond(200, json=OHLCV_PAYLOAD)
    provider.get_ohlcv("P1", "1h")
    provider.get_ohlcv("P1", "1h")
    assert r.call_count == 1
    assert dict(r.calls.last.request.url.params) == {"aggregate": "1", "limit": "300"}


def test_ohlcv_404_is_none(respx_mock, provider):
    respx_mock.get(OHLCV_1H).respond(404)
    assert provider.get_ohlcv("P1", "1h") is None


def test_token_info_cached(respx_mock, provider):
    r = respx_mock.get(INFO).respond(200, json=json.loads((PAY / "token_info_min.json").read_text()))
    assert provider.get_token_info("M1").holders_count == 12345
    provider.get_token_info("M1")
    assert r.call_count == 1


def test_universe_not_ready(provider):
    with pytest.raises(UniverseNotReady):
        provider.get_universe()


def test_provider_from_env(tmp_path):
    p = provider_from_env({"COINGECKO_API_KEY": "K", "CACHE_PATH": str(tmp_path / "x.db"), "DAILY_CREDIT_BUDGET": "123", "UNIVERSE_SIZE": "40"})
    assert p.budget_status().daily_budget == 123 and p.universe_size == 40

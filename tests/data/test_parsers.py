import json
from pathlib import Path

from sol_core.data.parsers import parse_megafilter_page, parse_ohlcv, timeframe_to_cg, to_float, to_int
from tests.conftest import NOW

PAYLOADS = Path(__file__).parent / "payloads"


def load(name):
    return json.loads((PAYLOADS / name).read_text())


def test_megafilter_null_market_cap_stays_none():
    p = parse_megafilter_page(load("megafilter_min.json"), NOW)[0]
    assert p.market_cap_usd is None and p.fdv_usd == 1500000.5


def test_parse_float_strings_and_nulls():
    assert to_float("12.5") == 12.5 and to_float("") is None and to_float(None) is None and to_float("abc") is None


def test_to_int():
    assert to_int("7") == 7 and to_int(None) is None and to_int("x") is None


def test_mint_prefix_stripped_and_symbol():
    p = parse_megafilter_page(load("megafilter_min.json"), NOW)[0]
    assert p.base_token_mint == "MintBonk111111111111111111111111111111" and p.symbol == "BONK"
    assert p.dex == "raydium" and p.pool_address == "PoolBonk1111111111111111111111111111111"


def test_windows_parsed():
    p = parse_megafilter_page(load("megafilter_min.json"), NOW)[0]
    assert p.volume_usd["h1"] == 9000.0 and p.buys["h1"] == 40 and p.sellers["h1"] == 15
    assert p.price_change_pct["h1"] == -2.25 and set(p.volume_usd) == {"m5", "h1", "h6", "h24"}


def test_missing_windows_are_none_not_zero():
    p = parse_megafilter_page(load("megafilter_min.json"), NOW)[1]
    assert p.liquidity_usd is None and p.buys["h1"] is None and p.buyers["h24"] is None and p.volume_usd["h1"] is None
    assert p.pool_created_at is None


def test_extra_fields():
    p = parse_megafilter_page(load("megafilter_min.json"), NOW)[0]
    assert p.extra["gt_score"] == 72.5 and p.as_of == NOW


def test_ohlcv_sorted_ascending_dedup():
    o = parse_ohlcv(load("ohlcv_min.json"), "P1", "1h", NOW)
    assert o.ts.tolist() == [100, 200, 300] and o.close.tolist() == [1.0, 1.2, 1.25]


def test_timeframe_mapping():
    assert timeframe_to_cg("15m") == ("minute", 15) and timeframe_to_cg("4h") == ("hour", 4) and timeframe_to_cg("1d") == ("day", 1)

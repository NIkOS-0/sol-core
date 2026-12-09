import json
from pathlib import Path

import numpy as np

from sol_core.data.fixtures import FixtureProvider
from sol_core.data.parsers import parse_token_info
from sol_core.data.regularize import regularize
from sol_core.data.types import Ohlcv
from tests.conftest import NOW

P = Path(__file__).parent


def test_parse_token_info_holders():
    t = parse_token_info(json.loads((P / "payloads/token_info_min.json").read_text()), NOW)
    assert t.mint == "MintBonk111111111111111111111111111111" and t.holders_count == 12345
    assert t.top10_holders_pct == 23.5 and t.gt_score == 81.65 and t.is_honeypot is False


def test_parse_token_info_missing_holders():
    t = parse_token_info({"data": {"attributes": {"address": "M"}}}, NOW)
    assert t.holders_count is None and t.top10_holders_pct is None and t.is_honeypot is None


def test_fixture_token_info():
    prov = FixtureProvider(P / "fixture_root")
    assert prov.get_token_info("MintBonk111111111111111111111111111111").holders_count == 12345
    assert prov.get_token_info("NOPE") is None


def _o(ts, close, vol):
    c = np.array(close, dtype=float)
    return Ohlcv("P", "5m", np.array(ts, dtype=np.int64), c.copy(), c.copy(), c.copy(), c, np.array(vol, dtype=float), NOW)


def test_regularize_fills_gaps_flat():
    o = regularize(_o([0, 300, 900], [1.0, 2.0, 3.0], [10, 20, 30]))
    assert o.ts.tolist() == [0, 300, 600, 900]
    assert o.close.tolist() == [1.0, 2.0, 2.0, 3.0] and o.high[2] == o.low[2] == o.open[2] == 2.0
    assert o.volume.tolist() == [10, 20, 0, 30]


def test_regularize_noop_without_gaps():
    o = _o([0, 300], [1.0, 2.0], [1, 1])
    assert regularize(o).ts.tolist() == [0, 300]


def test_regularize_empty():
    assert len(regularize(_o([], [], []))) == 0


def test_fixture_ohlcv_is_regularized():
    o = FixtureProvider(P / "fixture_root").get_ohlcv("P2", "1h")
    assert o.ts.tolist() == [0, 3600, 7200, 10800] and o.volume.tolist() == [10, 20, 0, 30]


def test_regularize_leaves_off_grid_diffs():
    assert regularize(_o([0, 100, 200], [1.0, 1.0, 1.0], [1, 1, 1])).ts.tolist() == [0, 100, 200]

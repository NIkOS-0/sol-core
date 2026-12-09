import numpy as np

from sol_core.data.types import Ohlcv, Universe
from tests.conftest import NOW, make_pool


def test_universe_filter_by_mint():
    u = Universe("solana", NOW, (make_pool("P1", "M1"), make_pool("P2", "M2")), "test")
    assert [p.pool_address for p in u.filter(mints=["M2"], pool_addresses=None).pools] == ["P2"]


def test_universe_filter_none_returns_all():
    u = Universe("solana", NOW, (make_pool("P1", "M1"),), "test")
    assert len(u.filter(None, None).pools) == 1


def test_universe_filter_both_intersect():
    u = Universe("solana", NOW, (make_pool("P1", "M1"), make_pool("P2", "M1")), "test")
    assert [p.pool_address for p in u.filter(mints=["M1"], pool_addresses=["P2"]).pools] == ["P2"]


def test_universe_by_address():
    u = Universe("solana", NOW, (make_pool("P1", "M1"),), "test")
    assert u.by_address()["P1"].base_token_mint == "M1"


def test_ohlcv_len():
    arr = np.array([1.0, 2.0])
    o = Ohlcv("P1", "1h", np.array([1, 2], dtype=np.int64), arr, arr, arr, arr, arr, NOW)
    assert len(o) == 2

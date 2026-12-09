from pathlib import Path

import pytest

from sol_core.data.fixtures import FixtureProvider

ROOT = Path(__file__).parent / "fixture_root"


@pytest.fixture
def fixture_root():
    return ROOT


def test_universe_dedup(fixture_root):
    assert len(FixtureProvider(fixture_root).get_universe().pools) == 2


def test_universe_as_of_from_meta(fixture_root):
    assert FixtureProvider(fixture_root).get_universe().as_of.isoformat() == "2026-12-10T12:00:00+00:00"


def test_ohlcv_limit_and_before(fixture_root):
    o = FixtureProvider(fixture_root).get_ohlcv("P1", "1h", limit=1, before_ts=300)
    assert o.ts.tolist() == [200]


def test_ohlcv_limit_takes_latest(fixture_root):
    assert FixtureProvider(fixture_root).get_ohlcv("P1", "1h", limit=2).ts.tolist() == [200, 300]


def test_missing_ohlcv_is_none(fixture_root):
    assert FixtureProvider(fixture_root).get_ohlcv("NOPE", "1h") is None


def test_requests_recorded(fixture_root):
    p = FixtureProvider(fixture_root)
    p.get_ohlcv("P1", "1h")
    assert p.ohlcv_requests == [("P1", "1h")]


def test_budget_unlimited(fixture_root):
    assert FixtureProvider(fixture_root).budget_status().exhausted_all is False

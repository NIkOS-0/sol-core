from datetime import datetime

import pytest

from sol_core.data.budget import BudgetGovernor
from sol_core.data.cache import SqliteCache
from sol_core.errors import BudgetExhausted


class Clock:
    def __init__(self):
        self.t = datetime.fromisoformat("2026-12-10T12:00:00+00:00").timestamp()

    def set(self, iso):
        self.t = datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def sleeps(clock):
    log = []

    def sleep(s):
        log.append(s)
        clock.t += s
    sleep.log = log
    return sleep


@pytest.fixture
def gov_factory(tmp_path, clock, sleeps):
    def make(**kw):
        return BudgetGovernor(SqliteCache(tmp_path / "c.db", clock=clock), clock=clock, sleep=sleeps, **kw)
    return make


def test_background_stops_at_80_percent(gov_factory):
    g = gov_factory(daily_budget=10)
    for _ in range(8):
        g.acquire("background")
    with pytest.raises(BudgetExhausted):
        g.acquire("background")
    g.acquire("interactive")
    g.acquire("interactive")
    with pytest.raises(BudgetExhausted):
        g.acquire("interactive")
    assert g.status().exhausted_all and g.status().exhausted_background


def test_daily_counter_persists_across_instances(tmp_path):
    a = BudgetGovernor(SqliteCache(tmp_path / "c.db"), daily_budget=100)
    a.acquire()
    b = BudgetGovernor(SqliteCache(tmp_path / "c.db"), daily_budget=100)
    assert b.status().calls_today == 1


def test_counter_resets_at_utc_midnight(gov_factory, clock):
    clock.set("2026-12-10T23:59:59Z")
    g = gov_factory(daily_budget=100)
    g.acquire()
    clock.set("2026-12-11T00:00:01Z")
    assert g.status().calls_today == 0


def test_rpm_waits(gov_factory, sleeps):
    g = gov_factory(rpm_limit=2, max_wait_s=60)
    g.acquire()
    g.acquire()
    g.acquire()
    assert sleeps.log and 0 < sleeps.log[0] <= 60


def test_rpm_wait_too_long_raises(gov_factory):
    g = gov_factory(rpm_limit=1, max_wait_s=5)
    g.acquire()
    with pytest.raises(BudgetExhausted):
        g.acquire()

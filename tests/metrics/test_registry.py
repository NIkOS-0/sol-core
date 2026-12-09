from datetime import UTC, datetime

import numpy as np
import pytest

from sol_core.data.types import WINDOWS, BudgetStatus, Ohlcv, Universe
from sol_core.errors import InvalidParams, UnknownMetric
from sol_core.metrics.registry import MetricContext, MetricDef, MetricRegistry, MetricValue, ParamSpec
from tests.conftest import NOW, make_pool


def _rv_compute(ctx, params):
    return MetricValue(1.0, "ratio", "computed", ctx.snapshot.as_of)


@pytest.fixture
def reg_with_rv():
    reg = MetricRegistry()
    reg.register(MetricDef(
        id="relative_volume", label="Relative volume", unit="ratio", cost="free", source="computed",
        params=(ParamSpec("window", "window", "h1", choices=WINDOWS), ParamSpec("baseline", "window", "h24", choices=("h6", "h24"))),
        description="Volume vs baseline", compute=_rv_compute,
    ))
    return reg


class CountingProvider:
    def __init__(self):
        self.calls = 0

    def get_universe(self):
        raise NotImplementedError

    def get_ohlcv(self, pool_address, timeframe, limit=300, before_ts=None, priority="interactive"):
        self.calls += 1
        a = np.array([1.0])
        return Ohlcv(pool_address, timeframe, np.array([1], dtype=np.int64), a, a, a, a, a, datetime.now(UTC))

    def budget_status(self):
        return BudgetStatus(0, 1, 0.2, 1, False, False)


def test_validate_params_fills_defaults(reg_with_rv):
    assert reg_with_rv.validate_params("relative_volume", {}) == {"window": "h1", "baseline": "h24"}


def test_validate_params_rejects_bad_choice(reg_with_rv):
    with pytest.raises(InvalidParams):
        reg_with_rv.validate_params("relative_volume", {"window": "h2"})


def test_validate_params_rejects_unknown_key(reg_with_rv):
    with pytest.raises(InvalidParams):
        reg_with_rv.validate_params("relative_volume", {"foo": 1})


def test_validate_hook_called():
    def no_same(p):
        if p["a"] == p["b"]:
            raise InvalidParams("same")
    reg = MetricRegistry()
    reg.register(MetricDef(id="m", label="m", unit="ratio", cost="free", source="computed",
                           params=(ParamSpec("a", "int", 1), ParamSpec("b", "int", 2)), description="", compute=_rv_compute,
                           validate=no_same))
    with pytest.raises(InvalidParams):
        reg.validate_params("m", {"b": 1})


def test_int_param_bounds():
    reg = MetricRegistry()
    reg.register(MetricDef(id="m", label="m", unit="ratio", cost="free", source="computed",
                           params=(ParamSpec("period", "int", 14, min=2, max=200),), description="", compute=_rv_compute))
    with pytest.raises(InvalidParams):
        reg.validate_params("m", {"period": 1})
    with pytest.raises(InvalidParams):
        reg.validate_params("m", {"period": "x"})


def test_duplicate_register(reg_with_rv):
    with pytest.raises(ValueError):
        reg_with_rv.register(reg_with_rv.get("relative_volume"))


def test_unknown_metric():
    with pytest.raises(UnknownMetric):
        MetricRegistry().get("nope")


def test_catalog_marks_unavailable(reg_with_rv):
    reg_with_rv.mark_unavailable("relative_volume", "H1 failed")
    item = reg_with_rv.to_catalog()[0]
    assert item["available"] is False and item["unavailable_reason"] == "H1 failed"
    assert item["supports_series"] is False and item["params"][0]["name"] == "window"


def test_context_memoizes_ohlcv():
    pool = make_pool("P1", "M1")
    prov = CountingProvider()
    ctx = MetricContext(pool, Universe("solana", NOW, (pool,), "t"), prov)
    ctx.ohlcv("1h")
    ctx.ohlcv("1h")
    assert ctx.ohlcv_calls == 1 and prov.calls == 1


class TokenProvider(CountingProvider):
    def get_token_info(self, mint, priority="interactive"):
        self.calls += 1
        return None


def test_context_memoizes_token_info_even_none():
    pool = make_pool("P1", "M1")
    prov = TokenProvider()
    ctx = MetricContext(pool, Universe("solana", NOW, (pool,), "t"), prov)
    assert ctx.token_info() is None and ctx.token_info() is None
    assert ctx.token_info_calls == 1 and prov.calls == 1

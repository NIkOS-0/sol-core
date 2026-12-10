"""Metric registry types. FROZEN CONTRACT after gate G1 — see docs/contracts-changelog.md."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal

import numpy as np

from sol_core.data.provider import DataProvider, Priority
from sol_core.data.types import TIMEFRAME_SECONDS, WINDOWS, Ohlcv, PoolSnapshot, Timeframe, TokenInfo, Universe
from sol_core.errors import InvalidParams, UnknownMetric

Unit = Literal["usd", "pct", "ratio", "count", "hours", "index", "score"]
ParamType = Literal["window", "timeframe", "int", "float", "metric"]


@dataclass(frozen=True)
class ParamSpec:
    name: str
    type: ParamType
    default: object
    choices: tuple | None = None
    min: float | None = None
    max: float | None = None


@dataclass(frozen=True)
class MetricValue:
    value: float | None
    unit: Unit
    source: str
    as_of: datetime | None
    note: str | None = None


class MetricContext:
    """Per-pool evaluation context with memoized OHLCV access."""

    def __init__(self, snapshot: PoolSnapshot, universe: Universe, provider: DataProvider):
        self.snapshot = snapshot
        self.universe = universe
        self.provider = provider
        self.priority: Priority = "interactive"
        self.ohlcv_calls = 0
        self.token_info_calls = 0
        self._ohlcv: dict[tuple[str, int], Ohlcv | None] = {}
        self._token_info: TokenInfo | None = None
        self._token_info_loaded = False

    def ohlcv(self, timeframe: Timeframe, limit: int = 300) -> Ohlcv | None:
        key = (timeframe, limit)
        if key not in self._ohlcv:
            self.ohlcv_calls += 1
            self._ohlcv[key] = self.provider.get_ohlcv(
                self.snapshot.pool_address, timeframe, limit=limit, priority=self.priority
            )
        return self._ohlcv[key]

    def token_info(self) -> TokenInfo | None:
        if not self._token_info_loaded:
            self.token_info_calls += 1
            self._token_info = self.provider.get_token_info(self.snapshot.base_token_mint, priority=self.priority)
            self._token_info_loaded = True
        return self._token_info


@dataclass(frozen=True)
class MetricDef:
    id: str
    label: str
    unit: Unit
    cost: Literal["free", "token_info", "ohlcv"]
    source: Literal["coingecko", "computed"]
    params: tuple[ParamSpec, ...]
    description: str
    compute: Callable[[MetricContext, dict], MetricValue]
    series: Callable[[MetricContext, dict], np.ndarray | None] | None = None
    validate: Callable[[dict], None] | None = None
    methodology_version: str = "1"
    available: bool = True
    unavailable_reason: str | None = None
    min_value: float | None = None  # lowest value the metric can take (e.g. 0 for depths, counts, USD)


def _check_param(spec: ParamSpec, value: object) -> object:
    if spec.type in ("int", "float"):
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidParams(f"param '{spec.name}' must be a number")
        if spec.type == "int":
            if float(value) != int(value):
                raise InvalidParams(f"param '{spec.name}' must be an integer")
            value = int(value)
        else:
            value = float(value)
        if spec.min is not None and value < spec.min:
            raise InvalidParams(f"param '{spec.name}' must be >= {spec.min}")
        if spec.max is not None and value > spec.max:
            raise InvalidParams(f"param '{spec.name}' must be <= {spec.max}")
    else:
        if not isinstance(value, str):
            raise InvalidParams(f"param '{spec.name}' must be a string")
        if spec.type == "window" and value not in WINDOWS:
            raise InvalidParams(f"param '{spec.name}' must be one of {WINDOWS}")
        if spec.type == "timeframe" and value not in TIMEFRAME_SECONDS:
            raise InvalidParams(f"param '{spec.name}' must be a timeframe")
    if spec.choices is not None and value not in spec.choices:
        raise InvalidParams(f"param '{spec.name}' must be one of {spec.choices}")
    return value


class MetricRegistry:
    def __init__(self) -> None:
        self._defs: dict[str, MetricDef] = {}

    def register(self, d: MetricDef) -> None:
        if d.id in self._defs:
            raise ValueError(f"metric '{d.id}' already registered")
        self._defs[d.id] = d

    def get(self, metric_id: str) -> MetricDef:
        try:
            return self._defs[metric_id]
        except KeyError:
            raise UnknownMetric(f"unknown metric '{metric_id}'") from None

    def list(self) -> list[MetricDef]:
        return list(self._defs.values())

    def validate_params(self, metric_id: str, params: dict) -> dict:
        d = self.get(metric_id)
        known = {p.name: p for p in d.params}
        extra = set(params) - set(known)
        if extra:
            raise InvalidParams(f"unknown params for '{metric_id}': {sorted(extra)}")
        out: dict = {}
        for name, spec in known.items():
            out[name] = _check_param(spec, params[name]) if name in params else spec.default
        if d.validate is not None:
            d.validate(out)
        return out

    def mark_unavailable(self, metric_id: str, reason: str) -> None:
        self._defs[metric_id] = replace(self.get(metric_id), available=False, unavailable_reason=reason)

    def to_catalog(self) -> list[dict]:
        return [
            {
                "id": d.id,
                "label": d.label,
                "unit": d.unit,
                "cost": d.cost,
                "source": d.source,
                "params": [
                    {"name": p.name, "type": p.type, "default": p.default,
                     "choices": list(p.choices) if p.choices is not None else None, "min": p.min, "max": p.max}
                    for p in d.params
                ],
                "description": d.description,
                "available": d.available,
                "unavailable_reason": d.unavailable_reason,
                "supports_series": d.series is not None,
                "min_value": d.min_value,
            }
            for d in self._defs.values()
        ]

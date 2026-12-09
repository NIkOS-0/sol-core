"""Tri-state condition evaluation (pass / fail / unknown)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from sol_core.dsl.models import Condition, ConditionGroup
from sol_core.engine.results import ConditionResult, Status
from sol_core.errors import InvalidParams, UnknownMetric
from sol_core.math.stats import pct_change
from sol_core.metrics.registry import MetricContext, MetricRegistry

Cost = Literal["free", "token_info", "ohlcv"]
COST_ORDER: dict[str, int] = {"free": 0, "token_info": 1, "ohlcv": 2}
OP_PARAMS = {"within_bars": 3, "bars": 12}
SERIES_OPS = {"crosses_above", "crosses_below", "increasing", "decreasing"}


def combine(op: Literal["AND", "OR", "NOT"], statuses: Sequence[Status]) -> Status:
    if op == "NOT":
        s = statuses[0]
        return "fail" if s == "pass" else "pass" if s == "fail" else "unknown"
    if op == "AND":
        if "fail" in statuses:
            return "fail"
        return "unknown" if "unknown" in statuses else "pass"
    if "pass" in statuses:
        return "pass"
    return "unknown" if "unknown" in statuses else "fail"


def metric_cost(item: Condition | ConditionGroup, registry: MetricRegistry) -> Cost:
    if isinstance(item, Condition):
        try:
            return registry.get(item.metric).cost
        except UnknownMetric:
            return "free"
    return max((metric_cost(i, registry) for i in item.items), key=COST_ORDER.__getitem__)


def split_params(cond: Condition) -> tuple[dict, dict]:
    metric_p = {k: v for k, v in cond.params.items() if k not in OP_PARAMS}
    op_p = {k: int(cond.params.get(k, d)) for k, d in OP_PARAMS.items()}
    return metric_p, op_p


def _compare(op: str, actual: float, value: float | None, value2: float | None) -> bool:
    if op == "gt":
        return actual > value
    if op == "gte":
        return actual >= value
    if op == "lt":
        return actual < value
    if op == "lte":
        return actual <= value
    return value <= actual <= value2  # between


def _series_status(op: str, s: np.ndarray, value: float | None, op_p: dict) -> tuple[Status, float | None, str | None]:
    s = s[~np.isnan(s)]
    if op in ("crosses_above", "crosses_below"):
        k = op_p["within_bars"]
        if len(s) < k + 1:
            return "unknown", None, "insufficient_history"
        tail = s[-(k + 1):]
        prev, cur = tail[:-1], tail[1:]
        hit = np.any((prev < value) & (cur >= value)) if op == "crosses_above" else np.any((prev > value) & (cur <= value))
        return ("pass" if hit else "fail"), float(s[-1]), None
    bars = op_p["bars"]
    if len(s) < bars:
        return "unknown", None, "insufficient_history"
    ch = pct_change(float(s[-bars]), float(s[-1]))
    if ch is None:
        return "unknown", None, "zero_base"
    thr = value or 0.0
    ok = ch > thr if op == "increasing" else ch < -thr
    return ("pass" if ok else "fail"), ch, None


def evaluate_condition(cond: Condition, ctx: MetricContext, registry: MetricRegistry, path: str) -> ConditionResult:
    metric_p, op_p = split_params(cond)
    base = dict(path=path, metric=cond.metric, params=cond.params, op=cond.op, value=cond.value, value2=cond.value2,
                required=cond.required, weight=cond.weight)
    try:
        d = registry.get(cond.metric)
        p = registry.validate_params(cond.metric, metric_p)
    except (UnknownMetric, InvalidParams) as e:
        return ConditionResult(**base, actual=None, status="unknown", unit="", source="", as_of=None, note=str(e))
    if not d.available:
        return ConditionResult(**base, actual=None, status="unknown", unit=d.unit, source=d.source, as_of=None,
                               note=d.unavailable_reason)
    if cond.op in SERIES_OPS:
        if d.series is None:
            return ConditionResult(**base, actual=None, status="unknown", unit=d.unit, source=d.source, as_of=None,
                                   note="operator requires series metric")
        series = d.series(ctx, p)
        if series is None or len(series) == 0:
            return ConditionResult(**base, actual=None, status="unknown", unit=d.unit, source=d.source, as_of=None, note="no_ohlcv")
        status, actual, note = _series_status(cond.op, np.asarray(series, dtype=float), cond.value, op_p)
        unit = "pct" if cond.op in ("increasing", "decreasing") else d.unit
        return ConditionResult(**base, actual=actual, status=status, unit=unit, source=d.source, as_of=ctx.snapshot.as_of, note=note)
    mv = d.compute(ctx, p)
    if mv.value is None:
        return ConditionResult(**base, actual=None, status="unknown", unit=mv.unit, source=mv.source, as_of=mv.as_of, note=mv.note)
    ok = _compare(cond.op, mv.value, cond.value, cond.value2)
    return ConditionResult(**base, actual=mv.value, status="pass" if ok else "fail", unit=mv.unit, source=mv.source,
                           as_of=mv.as_of, note=mv.note)


def evaluate_group(group: ConditionGroup, ctx: MetricContext, registry: MetricRegistry,
                   path: str = "filters") -> tuple[Status, list[ConditionResult]]:
    statuses: list[Status] = []
    leaves: list[ConditionResult] = []
    for i, item in enumerate(group.items):
        p = f"{path}.items[{i}]"
        if isinstance(item, Condition):
            r = evaluate_condition(item, ctx, registry, p)
            statuses.append(r.status)
            leaves.append(r)
        else:
            s, sub = evaluate_group(item, ctx, registry, p)
            statuses.append(s)
            leaves.extend(sub)
    return combine(group.op, statuses), leaves

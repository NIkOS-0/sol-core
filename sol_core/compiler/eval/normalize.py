"""Order-insensitive comparison key for compiled queries (H5 evaluation)."""

from __future__ import annotations

from sol_core.dsl.models import Condition, ConditionGroup, Query
from sol_core.engine.evaluate import split_params
from sol_core.errors import InvalidParams, UnknownMetric
from sol_core.metrics.registry import MetricRegistry

OP_FAMILY = {"gt": "gt", "gte": "gt", "lt": "lt", "lte": "lt"}


def _r(v: float | None) -> float | None:
    return None if v is None else round(float(v), 4)


def _leaves(g: ConditionGroup):
    for it in g.items:
        if isinstance(it, Condition):
            yield it
        else:
            yield from _leaves(it)


def normalize(query: Query, registry: MetricRegistry | None = None) -> frozenset[tuple]:
    out: set[tuple] = set()
    for c in _leaves(query.filters) if query.filters else []:
        metric_p, op_p = split_params(c)
        if registry is not None:
            try:
                metric_p = registry.validate_params(c.metric, metric_p)
            except (UnknownMetric, InvalidParams):
                pass
        out.add((c.metric, OP_FAMILY.get(c.op, c.op), _r(c.value), _r(c.value2), c.required, tuple(sorted(metric_p.items()))))
    for p in query.patterns:
        out.add(("pattern", p.library_id or p.source, p.timeframe, p.invert))
    return frozenset(out)

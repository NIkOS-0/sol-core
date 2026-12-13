"""Structural validation of a Query against the metric registry and pattern library.

Used by the executor (every /search/execute call) and by the compiler (plus its compile-only rules).
"""

from __future__ import annotations

from collections.abc import Iterator

from sol_core.dsl.models import Condition, ConditionGroup, Query
from sol_core.engine.evaluate import SERIES_OPS, split_params
from sol_core.errors import InvalidParams, UnknownMetric
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary

SCORE_KEYS = {"final_score", "pattern_similarity", "analytics_match"}


def leaves(node: ConditionGroup) -> Iterator[Condition]:
    for it in node.items:
        if isinstance(it, Condition):
            yield it
        else:
            yield from leaves(it)


def query_errors(query: Query, registry: MetricRegistry, library: PatternLibrary | None) -> list[str]:
    """Errors that make a query meaningless: unknown/unavailable metrics, bad params, unknown patterns, bad ranking."""
    errors: list[str] = []
    for c in leaves(query.filters) if query.filters else []:
        try:
            d = registry.get(c.metric)
        except UnknownMetric:
            errors.append(f"unknown metric '{c.metric}'")
            continue
        if not d.available:
            errors.append(f"metric '{c.metric}' is unavailable: {d.unavailable_reason}")
        metric_p, _ = split_params(c)
        try:
            registry.validate_params(c.metric, metric_p)
        except InvalidParams as e:
            errors.append(f"invalid params for '{c.metric}': {e}")
        if c.op in SERIES_OPS and d.series is None:
            errors.append(f"operator '{c.op}' requires a series metric; '{c.metric}' is a snapshot value")
    if library is not None:
        for i, p in enumerate(query.patterns):
            if p.source == "library" and p.library_id not in library.ids():
                errors.append(f"unknown pattern '{p.library_id}' (patterns[{i}])")
    by = query.ranking.by
    if by not in SCORE_KEYS:
        try:
            registry.validate_params(by, dict(query.ranking.params))
        except (UnknownMetric, InvalidParams) as e:
            errors.append(f"invalid ranking '{by}': {e}")
    return errors

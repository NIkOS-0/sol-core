"""Semantic validation of compiled queries against the metric registry and pattern library."""

from __future__ import annotations

import re

from sol_core.dsl.models import Condition, ConditionGroup, Query
from sol_core.engine.evaluate import SERIES_OPS, split_params
from sol_core.errors import InvalidParams, UnknownMetric
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary

SCORE_KEYS = {"final_score", "pattern_similarity", "analytics_match"}
_FDV_WORDS = re.compile(r"\bfdv\b|fully[\s-]+diluted", re.IGNORECASE)


def _leaves(node: ConditionGroup):
    for it in node.items:
        if isinstance(it, Condition):
            yield it
        else:
            yield from _leaves(it)


def semantic_errors(query: Query, registry: MetricRegistry, library: PatternLibrary, source_text: str) -> list[str]:
    errors: list[str] = []
    leaves = list(_leaves(query.filters)) if query.filters else []
    for c in leaves:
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
        if d.min_value is not None and c.op not in ("increasing", "decreasing"):
            for v in (c.value, c.value2):
                if v is not None and v < d.min_value:
                    errors.append(f"'{c.metric}' is always ≥ {d.min_value:g} ({d.description[:80]}); threshold {v:g} is outside its range")
        if c.op in SERIES_OPS and d.series is None:
            errors.append(f"operator '{c.op}' requires a series metric; '{c.metric}' is a snapshot value")
    if any(c.metric == "fdv_usd" for c in leaves) and not _FDV_WORDS.search(source_text):
        errors.append("fdv_usd used without explicit mention; use market_cap_usd")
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

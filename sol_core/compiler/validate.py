"""Semantic validation of compiled queries against the metric registry and pattern library."""

from __future__ import annotations

import re

from sol_core.dsl.models import Query
from sol_core.engine.validate import SCORE_KEYS, leaves, query_errors
from sol_core.errors import UnknownMetric
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary

__all__ = ["SCORE_KEYS", "semantic_errors"]

_FDV_WORDS = re.compile(r"\bfdv\b|fully[\s-]+diluted", re.IGNORECASE)


def semantic_errors(query: Query, registry: MetricRegistry, library: PatternLibrary, source_text: str) -> list[str]:
    """query_errors plus compile-only rules: thresholds outside a metric's domain, FDV used without being asked for."""
    errors = query_errors(query, registry, library)
    conds = list(leaves(query.filters)) if query.filters else []
    for c in conds:
        try:
            d = registry.get(c.metric)
        except UnknownMetric:
            continue
        if d.min_value is not None and c.op not in ("increasing", "decreasing"):
            for v in (c.value, c.value2):
                if v is not None and v < d.min_value:
                    errors.append(f"'{c.metric}' is always ≥ {d.min_value:g} ({d.description[:80]}); threshold {v:g} is outside its range")
    if any(c.metric == "fdv_usd" for c in conds) and not _FDV_WORDS.search(source_text):
        errors.append("fdv_usd used without explicit mention; use market_cap_usd")
    return errors

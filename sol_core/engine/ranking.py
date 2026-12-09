"""Scores and ordering."""

from __future__ import annotations

from typing import Literal

from sol_core.engine.results import ConditionResult, Match, PatternResult


def analytics_match(results: list[ConditionResult]) -> float | None:
    soft = [r for r in results if not r.required and r.status != "unknown"]
    total = sum(r.weight for r in soft)
    if total == 0:
        return None
    return sum(r.weight for r in soft if r.status == "pass") / total


def soft_weight(results: list[ConditionResult]) -> float:
    return sum(r.weight for r in results if not r.required and r.status != "unknown")


def final_score(analytics: float | None, w_a: float, pattern: float | None, w_p: float) -> float | None:
    a = w_a if analytics is not None else 0.0
    p = w_p if pattern is not None else 0.0
    if a + p == 0:
        return None
    return ((analytics or 0.0) * a + (pattern or 0.0) * p) / (a + p)


def data_coverage(conds: list[ConditionResult], pats: list[PatternResult]) -> float:
    statuses = [c.status for c in conds] + [p.status for p in pats]
    if not statuses:
        return 1.0
    return sum(s != "unknown" for s in statuses) / len(statuses)


def sort_matches(matches: list[Match], order: Literal["asc", "desc"]) -> list[Match]:
    known = [m for m in matches if m.rank_value is not None]
    unknown = [m for m in matches if m.rank_value is None]
    known.sort(key=lambda m: m.rank_value, reverse=order == "desc")
    return known + unknown

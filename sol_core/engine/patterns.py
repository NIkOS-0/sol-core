"""Pattern stages of the cascade: lossless LB_Keogh prefilter, then exact similarity."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sol_core.data.provider import DataProvider
from sol_core.data.types import Ohlcv
from sol_core.dsl.models import PatternSpec, Query
from sol_core.engine.results import Exclusion, PatternResult
from sol_core.errors import BudgetExhausted
from sol_core.math.resample import resample, znorm
from sol_core.math.similarity import lb_keogh, pattern_similarity, similarity_from_distance
from sol_core.metrics.registry import MetricContext
from sol_core.patterns.library import PatternLibrary

if TYPE_CHECKING:
    from sol_core.engine.cascade import SearchExecutor, _Cand

OHLCV_LIMIT = 300
MIN_HISTORY_FRACTION = 0.8


def _series_of(o: Ohlcv, spec: PatternSpec) -> np.ndarray:
    return o.volume if spec.series == "volume" else o.close


def resolve_pattern(spec: PatternSpec, library: PatternLibrary, provider: DataProvider | None) -> np.ndarray | None:
    if spec.source == "library":
        raw = np.array(library.get(spec.library_id).points, dtype=float)
    elif spec.source == "drawn":
        raw = np.array(spec.points, dtype=float)
    else:
        tw = spec.token_window
        o = provider.get_ohlcv(tw.pool_address, spec.timeframe, limit=1000) if provider else None
        if o is None:
            return None
        mask = (o.ts >= tw.start_ts) & (o.ts <= tw.end_ts)
        raw = _series_of(o, spec)[mask]
        if len(raw) < 8:
            return None
    return resample(raw, spec.window_bars)


def candidate_series(ohlcv: Ohlcv | None, spec: PatternSpec) -> np.ndarray | None:
    if ohlcv is None:
        return None
    s = _series_of(ohlcv, spec)[-spec.window_bars:]
    if len(s) < MIN_HISTORY_FRACTION * spec.window_bars:
        return None
    return s


def _result(index: int, spec: PatternSpec, q: np.ndarray, status, sim=None, cand=None, ohlcv=None, note=None) -> PatternResult:
    zq = znorm(-q if spec.invert else q)
    matched, start, end = [], None, None
    if cand is not None:
        matched = [round(float(v), 4) for v in znorm(resample(cand, len(q)))]
        start, end = int(ohlcv.ts[-len(cand)]), int(ohlcv.ts[-1])
    return PatternResult(index=index, similarity=sim, status=status, required=spec.required, weight=spec.weight,
                         algorithm=spec.algorithm, timeframe=spec.timeframe, query_series=[round(float(v), 4) for v in zq],
                         matched_series=matched, matched_start_ts=start, matched_end_ts=end, note=note)


def evaluate_pattern(index: int, spec: PatternSpec, query_series: np.ndarray, ctx: MetricContext,
                     prefilter: bool = False) -> PatternResult:
    o = ctx.ohlcv(spec.timeframe, OHLCV_LIMIT)
    if o is None:
        return _result(index, spec, query_series, "unknown", note="no_ohlcv")
    cand = candidate_series(o, spec)
    if cand is None:
        return _result(index, spec, query_series, "unknown", note="insufficient_history")
    if prefilter and spec.algorithm == "dtw" and spec.required:
        q = -query_series if spec.invert else query_series
        bound = similarity_from_distance(lb_keogh(znorm(q), znorm(resample(cand, len(q))), spec.band), len(q))
        if bound < spec.min_similarity:
            return _result(index, spec, query_series, "fail", None, cand, o, note=f"pruned: similarity ≤ {bound:.2f}")
    sim = pattern_similarity(query_series, cand, spec.algorithm, spec.band, spec.invert)
    if sim is None:
        return _result(index, spec, query_series, "unknown", note="nan_in_series")
    return _result(index, spec, query_series, "pass" if sim >= spec.min_similarity else "fail", round(sim, 6), cand, o)


def run_pattern_stages(ex: SearchExecutor, query: Query, cands: list[_Cand], excl: list[Exclusion]):
    resolved = [resolve_pattern(p, ex.patterns, ex.provider) for p in query.patterns]
    warnings: list[str] = []
    not_eval = 0
    survivors_pre: list[_Cand] = []
    for idx, c in enumerate(cands):
        try:
            results = []
            for i, (spec, q) in enumerate(zip(query.patterns, resolved, strict=True)):
                if q is None:
                    results.append(PatternResult(index=i, similarity=None, status="unknown", required=spec.required,
                                                 weight=spec.weight, algorithm=spec.algorithm, timeframe=spec.timeframe,
                                                 query_series=[], matched_series=[], matched_start_ts=None,
                                                 matched_end_ts=None, note="pattern_unresolved"))
                else:
                    results.append(evaluate_pattern(i, spec, q, c.ctx, prefilter=ex.prefilter))
        except BudgetExhausted:
            not_eval += len(cands) - idx
            warnings.append("budget_exhausted")
            break
        c.pats = results
        pruned = any(r.note and r.note.startswith("pruned") for r in results)
        if not pruned:
            survivors_pre.append(c)
        else:
            excl.append(Exclusion(pool_address=c.snap.pool_address, symbol=c.snap.symbol, stage="pattern_prefilter",
                                  reason=next(r.note for r in results if r.note and r.note.startswith("pruned"))))
    exact: list[_Cand] = []
    for c in survivors_pre:
        hard = [r for r in c.pats if r.required]
        failed = [r for r in hard if r.status == "fail"]
        unknown = [r for r in hard if r.status == "unknown"]
        if failed or (unknown and query.missing_data_policy == "exclude"):
            r = (failed or unknown)[0]
            reason = (f"pattern {r.index}: similarity {r.similarity:.2f} < {query.patterns[r.index].min_similarity:.2f}"
                      if r.status == "fail" else f"pattern {r.index}: {r.note}")
            excl.append(Exclusion(pool_address=c.snap.pool_address, symbol=c.snap.symbol, stage="pattern_exact", reason=reason))
            continue
        c.unknown_required = c.unknown_required or bool(unknown)
        exact.append(c)
    return exact, len(survivors_pre), not_eval, warnings

"""Pattern stages of the cascade: lossless LB_Keogh prefilter, multi-scale exact similarity, structural confirmation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from sol_core.data.provider import DataProvider
from sol_core.data.types import Ohlcv
from sol_core.dsl.models import PatternSpec, Query
from sol_core.engine.results import Exclusion, PatternResult, StructureCheckOut
from sol_core.errors import BudgetExhausted
from sol_core.math.resample import resample, znorm
from sol_core.math.similarity import lb_keogh, pattern_similarity, similarity_from_distance
from sol_core.metrics.registry import MetricContext
from sol_core.patterns.library import PatternLibrary
from sol_core.patterns.structure import validate_structure

if TYPE_CHECKING:
    from sol_core.engine.cascade import SearchExecutor, _Cand

OHLCV_LIMIT = 300
MIN_HISTORY_FRACTION = 0.8
MIN_WINDOW = 16
SCALES = 7  # window lengths evenly spaced in [1-time_flex, 1+time_flex]·window_bars


def _series_of(o: Ohlcv, spec: PatternSpec) -> np.ndarray:
    return o.volume if spec.series == "volume" else o.close


def effective_min_similarity(spec: PatternSpec, library: PatternLibrary | None) -> float:
    if "min_similarity" in spec.model_fields_set or spec.source != "library" or library is None:
        return spec.min_similarity
    try:
        return library.get(spec.library_id).default_min_similarity
    except KeyError:
        return spec.min_similarity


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


def window_lengths(spec: PatternSpec, available: int) -> list[int]:
    wb, f = spec.window_bars, spec.time_flex
    lengths = sorted({max(MIN_WINDOW, round(wb * k)) for k in np.linspace(1 - f, 1 + f, SCALES)})
    return [n for n in lengths if n <= available]


def candidate_series(ohlcv: Ohlcv | None, spec: PatternSpec) -> np.ndarray | None:
    """End-anchored window of the nominal length (kept for callers that need a single window)."""
    if ohlcv is None:
        return None
    s = _series_of(ohlcv, spec)[-spec.window_bars:]
    if len(s) < MIN_HISTORY_FRACTION * spec.window_bars:
        return None
    return s


def _result(index: int, spec: PatternSpec, q: np.ndarray, status, sim=None, cand=None, ohlcv=None, note=None,
            structure=None) -> PatternResult:
    zq = znorm(-q if spec.invert else q)
    matched, start, end = [], None, None
    if cand is not None:
        matched = [round(float(v), 4) for v in znorm(resample(cand, len(q)))]
        start, end = int(ohlcv.ts[-len(cand)]), int(ohlcv.ts[-1])
    checks = [StructureCheckOut(name=c.name, value=c.value, threshold=c.threshold, ok=c.ok) for c in structure.checks] if structure else []
    return PatternResult(index=index, similarity=sim, status=status, required=spec.required, weight=spec.weight,
                         algorithm=spec.algorithm, timeframe=spec.timeframe, query_series=[round(float(v), 4) for v in zq],
                         matched_series=matched, matched_start_ts=start, matched_end_ts=end, note=note,
                         structure=checks, structure_ok=structure.ok if structure else None)


def evaluate_pattern(index: int, spec: PatternSpec, query_series: np.ndarray, ctx: MetricContext,
                     prefilter: bool = False, library: PatternLibrary | None = None) -> PatternResult:
    o = ctx.ohlcv(spec.timeframe, OHLCV_LIMIT)
    if o is None:
        return _result(index, spec, query_series, "unknown", note="no_ohlcv")
    series = _series_of(o, spec)
    lengths = window_lengths(spec, len(series))
    if not lengths:
        if len(series) >= MIN_HISTORY_FRACTION * spec.window_bars:
            lengths = [len(series)]
        else:
            return _result(index, spec, query_series, "unknown", note="insufficient_history")
    threshold = effective_min_similarity(spec, library)
    q = -query_series if spec.invert else query_series
    if prefilter and spec.algorithm == "dtw" and spec.required:
        bounds = [similarity_from_distance(lb_keogh(znorm(q), znorm(resample(series[-n:], len(q))), spec.band), len(q)) for n in lengths]
        if max(bounds) < threshold:
            return _result(index, spec, query_series, "fail", None, series[-lengths[0]:], o,
                           note=f"pruned: similarity ≤ {max(bounds):.2f}")
    template_id = spec.library_id if spec.source == "library" else None
    scored = []
    for n in lengths:
        cand = series[-n:]
        sim = pattern_similarity(query_series, cand, spec.algorithm, spec.band, spec.invert)
        if sim is None:
            continue
        structure = validate_structure(template_id, cand) if template_id and not spec.invert else None
        scored.append((sim, cand, structure))
    if not scored:
        return _result(index, spec, query_series, "unknown", note="nan_in_series")
    confirmed = [s for s in scored if s[0] >= threshold and (s[2] is None or s[2].ok is not False)]
    sim, cand, structure = max(confirmed or scored, key=lambda s: s[0])
    if sim < threshold:
        status, note = "fail", None
    elif structure is not None and structure.ok is False:
        failed = ", ".join(c.name for c in structure.checks if not c.ok)
        status, note = "fail", f"structure failed: {failed}"
    else:
        status, note = "pass", None
    return _result(index, spec, query_series, status, round(sim, 6), cand, o, note, structure)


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
                    results.append(evaluate_pattern(i, spec, q, c.ctx, prefilter=ex.prefilter, library=ex.patterns))
        except BudgetExhausted:
            not_eval += len(cands) - idx
            warnings.append("budget_exhausted")
            break
        c.pats = results
        pruned = next((r.note for r in results if r.note and r.note.startswith("pruned")), None)
        if pruned is None:
            survivors_pre.append(c)
        else:
            excl.append(Exclusion(pool_address=c.snap.pool_address, symbol=c.snap.symbol, stage="pattern_prefilter", reason=pruned))
    exact: list[_Cand] = []
    for c in survivors_pre:
        hard = [r for r in c.pats if r.required]
        failed = [r for r in hard if r.status == "fail"]
        unknown = [r for r in hard if r.status == "unknown"]
        if failed or (unknown and query.missing_data_policy == "exclude"):
            r = (failed or unknown)[0]
            thr = effective_min_similarity(query.patterns[r.index], ex.patterns)
            if r.status == "fail":
                reason = (f"pattern {r.index}: {r.note} (similarity {r.similarity:.2f})" if r.note
                          else f"pattern {r.index}: similarity {r.similarity:.2f} < {thr:.2f}")
            else:
                reason = f"pattern {r.index}: {r.note}"
            excl.append(Exclusion(pool_address=c.snap.pool_address, symbol=c.snap.symbol, stage="pattern_exact", reason=reason))
            continue
        c.unknown_required = c.unknown_required or bool(unknown)
        exact.append(c)
    return exact, len(survivors_pre), not_eval, warnings

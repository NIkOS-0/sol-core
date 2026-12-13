"""FastAPI router with the endpoints both products expose (mounted under /api/v1 by each product)."""

from __future__ import annotations

import dataclasses

from fastapi import APIRouter, HTTPException

from sol_core.api.deps import CoreDeps
from sol_core.api.schemas import (
    CompileRequest,
    CompileResult,
    ExecuteRequest,
    HealthResponse,
    PatternTemplateOut,
    PoolDetail,
)
from sol_core.data.types import Timeframe
from sol_core.engine.results import SearchResult
from sol_core.errors import BudgetExhausted, InvalidQuery, LLMUnavailable, UniverseNotReady


def build_core_router(deps: CoreDeps) -> APIRouter:
    r = APIRouter()

    @r.post("/search/compile", response_model=CompileResult)
    def compile_query(req: CompileRequest) -> CompileResult:
        if deps.compiler is None:
            raise HTTPException(503, "llm_unavailable")
        try:
            return deps.compiler.compile(req.text)
        except LLMUnavailable:
            raise HTTPException(503, "llm_unavailable") from None

    @r.post("/search/execute", response_model=SearchResult)
    def execute(req: ExecuteRequest) -> SearchResult:
        try:
            return deps.executor.execute(req.query)
        except InvalidQuery as e:
            raise HTTPException(422, {"error": "invalid_query", "errors": e.errors}) from None
        except UniverseNotReady:
            raise HTTPException(503, "universe_not_ready") from None

    @r.get("/metrics")
    def metrics() -> list[dict]:
        return deps.registry.to_catalog()

    @r.get("/patterns", response_model=list[PatternTemplateOut])
    def patterns() -> list[PatternTemplateOut]:
        return [PatternTemplateOut(id=t.id, name=t.name, description=t.description, points=list(t.points),
                                   default_series=t.default_series, default_timeframe=t.default_timeframe, tags=list(t.tags),
                                   status=t.status, review=t.review)
                for t in deps.library.list()]

    @r.get("/pools/{address}", response_model=PoolDetail)
    def pool(address: str, tf: Timeframe | None = None) -> PoolDetail:
        try:
            snap = deps.provider.get_universe().by_address().get(address)
        except UniverseNotReady:
            raise HTTPException(503, "universe_not_ready") from None
        if snap is None:
            raise HTTPException(404, "pool_not_found")
        ohlcv = None
        if tf is not None:
            try:
                o = deps.provider.get_ohlcv(address, tf)
            except BudgetExhausted:
                raise HTTPException(429, "budget_exhausted") from None
            if o is not None:
                ohlcv = {"timeframe": tf, "ts": o.ts.tolist(), "open": o.open.tolist(), "high": o.high.tolist(),
                         "low": o.low.tolist(), "close": o.close.tolist(), "volume": o.volume.tolist()}
        snapshot = dataclasses.asdict(snap)
        for k in ("as_of", "pool_created_at"):
            snapshot[k] = snapshot[k].isoformat() if snapshot[k] else None
        return PoolDetail(snapshot=snapshot, ohlcv=ohlcv)

    @r.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        budget = deps.provider.budget_status()
        try:
            u = deps.provider.get_universe()
            as_of, size = u.as_of, len(u.pools)
        except UniverseNotReady:
            as_of, size = None, 0
        age = (deps.executor.clock() - as_of).total_seconds() if as_of is not None else None
        stale = age is not None and deps.executor.stale_after_s is not None and age > deps.executor.stale_after_s
        degraded = (as_of is None or stale or getattr(deps.provider, "last_refresh_error", None) is not None
                    or budget.exhausted_background)
        return HealthResponse(status="degraded" if degraded else "ok", universe_as_of=as_of, universe_age_s=age,
                              universe_size=size, budget=dataclasses.asdict(budget))

    return r

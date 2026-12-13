"""HTTP API schemas shared by products. FROZEN CONTRACT after gate G1."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from sol_core.dsl.models import Query


class CompileRequest(BaseModel):
    text: str = Field(min_length=3, max_length=1000)


class CompileResult(BaseModel):
    query: Query | None
    assumptions: list[str]
    unresolved: list[str]
    errors: list[str]
    model: str


class ExecuteRequest(BaseModel):
    query: Query


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    universe_as_of: datetime | None
    universe_age_s: float | None = None
    universe_size: int
    budget: dict


class PatternTemplateOut(BaseModel):
    id: str
    name: str
    description: str
    points: list[float]
    default_series: str
    default_timeframe: str
    tags: list[str]
    status: str = "stable"
    review: str | None = None


class PoolDetail(BaseModel):
    snapshot: dict
    ohlcv: dict | None

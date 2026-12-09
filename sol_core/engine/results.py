"""Search result models. FROZEN CONTRACT after gate G1 — see docs/contracts-changelog.md."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from sol_core.data.types import Timeframe
from sol_core.dsl.models import Op, Query

Status = Literal["pass", "fail", "unknown"]
StageName = Literal[
    "universe", "data_available", "hard_snapshot", "soft_snapshot_prerank", "ohlcv_fetch",
    "hard_series", "pattern_prefilter", "pattern_exact", "ranked",
]
KEY_METRIC_KEYS: frozenset[str] = frozenset(
    {"price_usd", "market_cap_usd", "fdv_usd", "liquidity_usd", "volume_usd_h24", "buys_h24", "sells_h24"}
)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConditionResult(_Model):
    path: str
    metric: str
    params: dict
    op: Op
    value: float | None
    value2: float | None
    actual: float | None
    status: Status
    required: bool
    weight: float
    unit: str
    source: str
    as_of: datetime | None
    note: str | None = None


class StructureCheckOut(_Model):
    name: str
    value: float
    threshold: str
    ok: bool


class PatternResult(_Model):
    index: int
    similarity: float | None
    status: Status
    required: bool
    weight: float
    algorithm: str
    timeframe: Timeframe
    query_series: list[float]
    matched_series: list[float]
    matched_start_ts: int | None
    matched_end_ts: int | None
    note: str | None = None
    structure: list[StructureCheckOut] = Field(default_factory=list)
    structure_ok: bool | None = None


class Match(_Model):
    pool_address: str
    base_token_mint: str
    symbol: str
    name: str
    dex: str
    status: Literal["match", "match_with_unknowns"]
    conditions: list[ConditionResult]
    patterns: list[PatternResult]
    analytics_match: float | None
    pattern_similarity: float | None
    final_score: float | None
    rank_value: float | None
    data_coverage: float
    key_metrics: dict[str, float | None]

    @field_validator("key_metrics")
    @classmethod
    def _exact_keys(cls, v: dict) -> dict:
        if set(v) != KEY_METRIC_KEYS:
            raise ValueError(f"key_metrics must have exactly {sorted(KEY_METRIC_KEYS)}")
        return v


class StageCount(_Model):
    name: StageName
    count: int


class Exclusion(_Model):
    pool_address: str
    symbol: str
    stage: StageName
    reason: str


class SearchResult(_Model):
    query: Query
    matches: list[Match]
    stages: list[StageCount]
    exclusions_sample: list[Exclusion] = Field(max_length=20)
    not_evaluated_budget: int
    warnings: list[str]
    as_of: datetime
    universe_as_of: datetime
    data_sources: list[str]
    calls_used: int
    core_version: str

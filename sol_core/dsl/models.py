"""Query DSL. FROZEN CONTRACT after gate G1 — see docs/contracts-changelog.md."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, model_validator

from sol_core.data.types import Timeframe

Op = Literal["gt", "gte", "lt", "lte", "between", "crosses_above", "crosses_below", "increasing", "decreasing"]
ParamValue = str | int | float | bool

_VALUE_REQUIRED: frozenset[str] = frozenset({"gt", "gte", "lt", "lte", "crosses_above", "crosses_below"})


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Condition(_Strict):
    kind: Literal["condition"] = "condition"
    metric: str
    op: Op
    value: float | None = None
    value2: float | None = None
    params: dict[str, ParamValue] = Field(default_factory=dict)
    required: bool = True
    weight: float = Field(1.0, gt=0)

    @model_validator(mode="after")
    def _check_values(self) -> Condition:
        if self.op == "between":
            if self.value is None or self.value2 is None:
                raise ValueError("'between' requires value and value2")
            if not self.value2 > self.value:
                raise ValueError("'between' requires value2 > value")
        elif self.op in _VALUE_REQUIRED and self.value is None:
            raise ValueError(f"'{self.op}' requires value")
        return self


def _item_tag(v: Any) -> str:
    if isinstance(v, dict):
        if "kind" in v:
            return v["kind"]
        return "condition" if "metric" in v else "group"
    return getattr(v, "kind", "condition")


Item = Annotated[
    Annotated[Condition, Tag("condition")] | Annotated["ConditionGroup", Tag("group")],
    Discriminator(_item_tag),
]


class ConditionGroup(_Strict):
    kind: Literal["group"] = "group"
    op: Literal["AND", "OR", "NOT"]
    items: list[Item] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_not(self) -> ConditionGroup:
        if self.op == "NOT" and len(self.items) != 1:
            raise ValueError("NOT group requires exactly one item")
        return self


class TokenWindowRef(_Strict):
    pool_address: str
    start_ts: int
    end_ts: int

    @model_validator(mode="after")
    def _check_range(self) -> TokenWindowRef:
        if self.end_ts <= self.start_ts:
            raise ValueError("end_ts must be greater than start_ts")
        return self


class PatternSpec(_Strict):
    source: Literal["library", "drawn", "token_window"]
    library_id: str | None = None
    points: list[float] | None = Field(None, min_length=8, max_length=512)
    token_window: TokenWindowRef | None = None
    series: Literal["price", "volume"] = "price"
    timeframe: Timeframe = "15m"
    window_bars: int = Field(64, ge=16, le=256)
    time_flex: float = Field(0.3, ge=0, le=0.75)
    algorithm: Literal["dtw", "euclidean", "pearson"] = "dtw"
    band: float = Field(0.1, ge=0, le=0.5)
    min_similarity: float = Field(0.8, ge=0, le=1)
    weight: float = Field(1.0, gt=0)
    invert: bool = False
    required: bool = True

    @model_validator(mode="after")
    def _check_source(self) -> PatternSpec:
        fields = {"library": self.library_id, "drawn": self.points, "token_window": self.token_window}
        for src, val in fields.items():
            if src == self.source and val is None:
                raise ValueError(f"source '{self.source}' requires its field")
            if src != self.source and val is not None:
                raise ValueError(f"field for source '{src}' must be empty when source is '{self.source}'")
        return self


class UniverseFilter(_Strict):
    mints: list[str] | None = None
    pool_addresses: list[str] | None = None


class Ranking(_Strict):
    by: str = "final_score"
    params: dict[str, ParamValue] = Field(default_factory=dict)
    order: Literal["asc", "desc"] = "desc"


class Query(_Strict):
    version: Literal["1.0"] = "1.0"
    network: Literal["solana"] = "solana"
    mode: Literal["analytics", "pattern", "hybrid"]
    universe_filter: UniverseFilter | None = None
    filters: ConditionGroup | None = None
    patterns: list[PatternSpec] = Field(default_factory=list, max_length=3)
    ranking: Ranking = Field(default_factory=Ranking)
    missing_data_policy: Literal["exclude", "include_unknown"] = "exclude"
    limit: int = Field(50, ge=1, le=200)
    assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_mode(self) -> Query:
        has_f, has_p = self.filters is not None, bool(self.patterns)
        if self.mode == "analytics" and (not has_f or has_p):
            raise ValueError("mode 'analytics' requires filters and no patterns")
        if self.mode == "pattern" and not has_p:
            raise ValueError("mode 'pattern' requires patterns")
        if self.mode == "hybrid" and not (has_f and has_p):
            raise ValueError("mode 'hybrid' requires filters and patterns")
        return self

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


ConditionGroup.model_rebuild()
Query.model_rebuild()

"""Build UI sample payloads by running the real engine over recorded fixtures (no hand-made numbers).

Usage: python scripts/make_samples.py   -> fixtures/samples/*.json
"""

import json
from pathlib import Path

from sol_core.api.schemas import CompileResult, PatternTemplateOut
from sol_core.data.fixtures import FixtureProvider
from sol_core.dsl.models import Query
from sol_core.engine.cascade import SearchExecutor
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "fixtures" / "samples"

ANALYTICS = {
    "mode": "analytics", "missing_data_policy": "include_unknown",
    "filters": {"op": "AND", "items": [
        {"metric": "liquidity_usd", "op": "gte", "value": 50000},
        {"metric": "market_cap_usd", "op": "lte", "value": 20000000},
        {"metric": "relative_volume", "op": "gte", "value": 1.2, "params": {"window": "h1", "baseline": "h24"}},
        {"metric": "buy_sell_count_ratio", "op": "gte", "value": 1.1, "params": {"window": "h1"}}]},
    "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"},
    "assumptions": ["'volume spike' interpreted as 1h volume ≥ 1.2× the hourly average of the previous 23h"],
    "limit": 50,
}
HYBRID = {
    "mode": "hybrid",
    "filters": {"op": "AND", "items": [
        {"metric": "liquidity_usd", "op": "gte", "value": 100000},
        {"metric": "rsi", "op": "lt", "value": 50, "params": {"tf": "1h"}, "required": False}]},
    "patterns": [{"source": "library", "library_id": "accumulation_range", "timeframe": "15m", "min_similarity": 0.5}],
    "limit": 20,
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ex = SearchExecutor(default_registry({"holders_count", "top10_holders_pct", "gt_score"}),
                        FixtureProvider(ROOT / "fixtures"), patterns=default_library())
    for name, q in (("sample_search_result.json", ANALYTICS), ("sample_search_result_hybrid.json", HYBRID)):
        r = ex.execute(Query.model_validate(q))
        (OUT / name).write_text(r.model_dump_json(indent=1))
        print(name, len(r.matches), "matches")
    compile_result = CompileResult(
        query=Query.model_validate(ANALYTICS), model="sample",
        assumptions=ANALYTICS["assumptions"], unresolved=["social sentiment"], errors=[])
    (OUT / "sample_compile_result.json").write_text(compile_result.model_dump_json(indent=1))
    templates = [PatternTemplateOut(id=t.id, name=t.name, description=t.description, points=list(t.points),
                                    default_series=t.default_series, default_timeframe=t.default_timeframe, tags=list(t.tags))
                 for t in default_library().list()]
    (OUT / "sample_pattern_templates.json").write_text(json.dumps([t.model_dump() for t in templates], indent=1))


if __name__ == "__main__":
    main()

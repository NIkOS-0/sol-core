import json
from pathlib import Path

from sol_core.compiler.eval.normalize import normalize
from sol_core.dsl.models import Query
from sol_core.metrics.catalog import default_registry
from tests.dsl.examples import SPEC_EXAMPLE_QUERY

CASES = Path(__file__).resolve().parents[2] / "sol_core" / "compiler" / "eval" / "cases.jsonl"


def test_normalize_ignores_order():
    a = Query.model_validate(SPEC_EXAMPLE_QUERY)
    b = Query.model_validate({**SPEC_EXAMPLE_QUERY, "filters": {"op": "AND", "items": list(reversed(SPEC_EXAMPLE_QUERY["filters"]["items"]))}})
    assert normalize(a) == normalize(b)


def test_normalize_op_family_and_defaults():
    reg = default_registry()
    a = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "rsi", "op": "lt", "value": 30, "params": {"tf": "1h"}}]}})
    b = Query.model_validate({"mode": "analytics", "filters": {"op": "AND", "items": [{"metric": "rsi", "op": "lte", "value": 30, "params": {"tf": "1h", "period": 14}}]}})
    assert normalize(a, reg) == normalize(b, reg)


def test_cases_file_shape():
    rows = [json.loads(x) for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 40
    kinds = [r["kind"] for r in rows]
    assert kinds.count("analytics") == 15 and kinds.count("pattern") == 10 and kinds.count("hybrid") == 10 and kinds.count("unresolved") == 5
    assert sum(r.get("lang") == "ru" for r in rows) == 5
    for r in rows:
        if r["expected"] is not None:
            Query.model_validate(r["expected"])

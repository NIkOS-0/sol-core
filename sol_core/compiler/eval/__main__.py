"""H5: compile every case with the configured LLM and report exact-match accuracy.

Usage: python -m sol_core.compiler.eval [--limit N]   (needs LLM_API_KEY, LLM_MODEL in env)
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from sol_core.compiler.compiler import QueryCompiler
from sol_core.compiler.eval.normalize import normalize
from sol_core.compiler.llm import llm_from_env
from sol_core.config import load_dotenv
from sol_core.dsl.models import Query
from sol_core.errors import LLMUnavailable
from sol_core.metrics.catalog import CONFIRMED_EXTRAS, default_registry
from sol_core.patterns.library import default_library

CASES = Path(__file__).with_name("cases.jsonl")
RESULTS = Path(__file__).resolve().parents[3] / "docs" / "spikes" / "results.md"


def score_case(case: dict, result, registry) -> bool:
    exp = case["expected"]
    if case["expected_unresolved"] and not result.unresolved:
        return False
    if exp is None:
        return result.query is None
    if result.query is None:
        return False
    return normalize(result.query, registry) == normalize(Query.model_validate(exp), registry)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    load_dotenv()
    client = llm_from_env()
    if client is None:
        raise SystemExit("LLM_API_KEY is not set (checked environment and .env in the repo root)")
    reg, lib = default_registry(CONFIRMED_EXTRAS), default_library()
    comp = QueryCompiler(reg, lib, client)
    cases = [json.loads(x) for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.limit:
        cases = cases[: a.limit]
    ok, fails = 0, []
    for case in cases:
        try:
            r = comp.compile(case["text"])
            good = score_case(case, r, reg)
        except LLMUnavailable as e:
            if ok == 0 and not fails:
                raise SystemExit(f"LLM call failed on the first case — check LLM_BASE_URL / LLM_MODEL / key: {e}") from None
            good, r = False, None
            fails.append((case["text"], f"llm error: {e}"))
        except Exception as e:  # noqa: BLE001 - report and continue
            good, r = False, None
            fails.append((case["text"], f"exception {type(e).__name__}: {e}"))
        ok += good
        if not good and r is not None:
            fails.append((case["text"], r.query.model_dump_json(exclude_defaults=True) if r.query else f"errors={r.errors}"))
    acc = ok / len(cases)
    lines = [f"model: {client.model}", f"accuracy: {ok}/{len(cases)} = {acc:.0%} (target ≥ 85%)"]
    lines += [f"FAIL: {t} → {o[:300]}" for t, o in fails]
    text = f"\n## H5 compiler eval — {datetime.now(UTC):%Y-%m-%d %H:%M UTC}\n\n" + "\n".join(f"- {x}" for x in lines) + "\n"
    print(text)
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()

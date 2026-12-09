"""System prompt and output schema for the query compiler."""

from __future__ import annotations

import json

from pydantic import BaseModel, Field

from sol_core.compiler.examples import EXAMPLES
from sol_core.dsl.models import Query
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary


class CompilerOutput(BaseModel):
    query: Query | None
    assumptions: list[str] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)


def compiler_output_schema() -> dict:
    return CompilerOutput.model_json_schema()


RULES = """You compile a user's description of token behaviour on Solana into the SolanaScope query DSL (JSON).
You never see market data and never invent numbers about the market. You only translate intent.

Rules:
1. Use ONLY metric ids from the METRICS list and their documented params. Never invent metrics or params.
2. If the user asks for something no metric covers, leave it out of the query and list it in "unresolved"
   (short phrase in the user's words). If nothing usable remains, set "query": null.
3. Metrics marked UNAVAILABLE must not be used; put the concept in "unresolved".
4. Every vague word you turn into a number goes into "assumptions", e.g.
   "big volume" -> relative_volume >= 3 (h1 vs h24): "'big volume' read as 1h volume ≥ 3× the previous hourly average".
5. Market cap and FDV are different. Use fdv_usd ONLY if the user explicitly says FDV or fully diluted; otherwise market_cap_usd.
6. Units: usd values are plain dollars (2M -> 2000000, 50k -> 50000); pct values are percent numbers (5% -> 5).
7. mode: "analytics" = filters only; "pattern" = patterns only; "hybrid" = both.
8. Conditions the user states as requirements are required=true (default). Preferences ("ideally", "preferably", "bonus if")
   are required=false and only affect ranking.
9. Chart shapes map to PATTERNS (source "library"). Default timeframe "15m", min_similarity 0.8 unless the user says otherwise.
   "inverted"/"upside-down" -> invert=true.
10. Series operators (crosses_above, crosses_below, increasing, decreasing) only on metrics marked SERIES.
    Operator params: within_bars (crosses, default 3), bars (increasing/decreasing, default 12) go into "params".
11. Ranking: by "final_score" for scored searches, by a metric id when the user asks for top N by something.
12. Patterns marked BETA have low precision on real data. Use one only if the user explicitly names that figure, and then
    add an assumption: "<figure> is a beta pattern (human review precision <review>) — treat matches as candidates".
13. Output strictly JSON matching the schema: {"query": {...} | null, "assumptions": [...], "unresolved": [...]}.
"""


def _metric_line(m: dict) -> str:
    params = ", ".join(
        f"{p['name']}={p['default']}" + (f" ∈ {p['choices']}" if p["choices"] else "") for p in m["params"]
    )
    flags = []
    if not m["available"]:
        flags.append("UNAVAILABLE")
    if m["supports_series"]:
        flags.append("SERIES")
    flag = f" [{', '.join(flags)}]" if flags else ""
    return f"- {m['id']} ({m['unit']}){flag}: {m['description']}" + (f" | params: {params}" if params else "")


def build_system_prompt(registry: MetricRegistry, library: PatternLibrary) -> str:
    metrics = "\n".join(_metric_line(m) for m in registry.to_catalog())
    patterns = "\n".join(
        f"- {t.id}" + (f" [BETA, review {t.review}]" if t.status == "beta" else "")
        + f": {t.description} (default {t.default_series}, {t.default_timeframe})" for t in library.list())
    shots = "\n\n".join(f"User: {e['text']}\nOutput: {json.dumps(e['output'], ensure_ascii=False)}" for e in EXAMPLES)
    return f"{RULES}\nMETRICS:\n{metrics}\n\nPATTERNS:\n{patterns}\n\nEXAMPLES:\n{shots}\n"

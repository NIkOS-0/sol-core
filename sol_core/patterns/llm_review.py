"""LLM review of pattern detections: a second opinion on real windows, used to calibrate thresholds and status.

The human review (fixtures/labels/pattern_review.json, 65 windows) covers the first 10 templates. For the v0.1.1
templates there is no human review yet, so an LLM judges every window the engine accepts on recorded fixtures.
Before its verdicts are used, the judge is scored against the 65 human labels (accuracy and Cohen's kappa).

The judge sees the price path as numbers (0-100) and as an ASCII chart, the textbook rules of the figure and the
window boundaries. It never sees our similarity score or structural checks, so it cannot just agree with them.

Usage (needs network access to OpenRouter):
  OPENROUTER_API_KEY=... python -m sol_core.patterns.llm_review --model qwen/qwen4-35b-a3b:tee --budget 2.5
  -> fixtures/labels/llm_review.json (verdicts + summary + recommendations)
"""

from __future__ import annotations

import argparse
import json
import os
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

import httpx
import numpy as np

from sol_core.data.fixtures import FixtureProvider
from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import PatternTemplate, default_library
from sol_core.patterns.structure import validate_structure

PROMPT_VERSION = "1"
SCALES = np.linspace(0.7, 1.3, 7)
WB, STEP, CONTEXT = 64, 8, 24

RULES: dict[str, str] = {
    "double_bottom": "After a decline, two distinct lows at about the same level separated by a clear bounce; "
                     "price then rises back to or above the bounce high (neckline).",
    "double_top": "After a rise, two distinct highs at about the same level separated by a clear pullback; "
                  "price then falls back to or below the pullback low (neckline).",
    "triple_bottom": "After a decline, three distinct lows at about the same level with clear bounces between them; "
                     "price then rises to or above the highs between the lows.",
    "triple_top": "After a rise, three distinct highs at about the same level with clear pullbacks between them; "
                  "price then falls to or below the lows between the highs.",
    "inverse_head_and_shoulders": "After a decline, three lows: the middle (head) clearly deepest, the outer two "
                                  "(shoulders) roughly equal; price then closes above the neckline joining the two highs.",
    "head_and_shoulders": "After a rise, three highs: the middle (head) clearly highest, the outer two (shoulders) "
                          "roughly equal; price then closes below the neckline joining the two lows.",
    "bull_rectangle": "A rise, then a sideways range bounded by flat support and resistance touched several times, "
                      "then a close above resistance.",
    "bear_rectangle": "A decline, then a sideways range bounded by flat support and resistance touched several times, "
                      "then a close below support.",
    "bull_flag": "A sharp, fast rally (pole) followed by a shorter, shallow consolidation drifting sideways or down "
                 "in a narrow channel; no new high.",
    "bear_flag": "A sharp, fast drop (pole) followed by a shorter, shallow consolidation drifting sideways or up "
                 "in a narrow channel; no new low.",
    "bull_pennant": "A sharp rally (pole) followed by a small converging triangle: swings get visibly smaller.",
    "bear_pennant": "A sharp drop (pole) followed by a small converging triangle: swings get visibly smaller.",
    "cup_and_handle": "A rounded U-shaped base with rims at similar heights, then a small, shallow pullback (handle) "
                      "near the right rim; price ends near the rim.",
    "inverted_cup_and_handle": "A rounded dome (inverted U) with similar edges, then a small, shallow bounce (handle) "
                               "near the right edge; price ends near that edge.",
    "symmetrical_triangle": "Several swings where highs get lower and lows get higher at similar rates, so the range "
                            "narrows toward an apex.",
    "rising_wedge": "Several swings in an upward channel where both highs and lows rise but lows rise faster, "
                    "so the channel narrows.",
    "falling_wedge": "Several swings in a downward channel where both highs and lows fall but highs fall faster, "
                     "so the channel narrows.",
    "accumulation_range": "After a clear decline, price moves sideways in a tight range.",
    "breakout_after_consolidation": "A long, flat, tight range followed by a sharp move up out of it.",
    "v_recovery": "A sharp decline to a single pointed low near the middle, then an equally sharp recovery to near "
                  "the starting level.",
    "pump_and_dump": "A fast spike up from a base, then a collapse that gives back most of the spike.",
    "steady_uptrend": "A persistent rise with higher highs and higher lows and small pullbacks.",
    "rounded_top": "A gradual rise that flattens into a broad dome, then a gradual decline.",
    "volume_spike": "Trading volume that is quiet for most of the window, then jumps to several times its usual level "
                    "near the end and stays elevated.",
}

SYSTEM = (
    "You are a strict technical analyst reviewing automatic chart-pattern detections on crypto price charts. "
    "Judge only the shape inside the marked window, using the context before it only to see the prior trend. "
    "Random wiggles, a single move, or a shape that needs squinting are NOT the pattern. Answer with JSON only."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "is_pattern": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "reason": {"type": "string", "maxLength": 300},
    },
    "required": ["is_pattern", "confidence", "reason"],
    "additionalProperties": False,
}


@dataclass
class Candidate:
    template: str
    pool: str
    timeframe: str
    end_ts: int
    bars: int
    similarity: float | None
    context: list[float]
    window_from: int
    human: bool | None = None
    checks: list[dict] = field(default_factory=list)


def levels(values: list[float]) -> list[int]:
    v = np.asarray(values, dtype=float)
    lo, hi = float(v.min()), float(v.max())
    return [int(round(x)) for x in ((v - lo) / (hi - lo) * 100 if hi > lo else np.zeros_like(v))]


def ascii_chart(values: list[float], window_from: int, rows: int = 12) -> str:
    """One column per bar: '.' = context before the window, '#' = window; top row = highest price."""
    lv = levels(values)
    grid = [[" "] * len(lv) for _ in range(rows)]
    for i, v in enumerate(lv):
        r = rows - 1 - min(rows - 1, int(v * rows / 101))
        grid[r][i] = "#" if i >= window_from else "."
    return "\n".join("".join(row).rstrip() for row in grid)


def build_prompt(t: PatternTemplate, c: Candidate) -> str:
    series = "price (close)" if t.default_series == "price" else "trading volume"
    lv = levels(c.context)
    return (
        f"Pattern to check: {t.name}.\nTextbook definition: {RULES.get(t.id, t.description)}\n\n"
        f"Series: {series}, {c.timeframe} bars, scaled 0-100 (0 = lowest, 100 = highest point shown).\n"
        f"Bars 1-{c.window_from} are context before the window; the window is bars {c.window_from + 1}-{len(lv)}.\n"
        f"Context: {lv[:c.window_from]}\nWindow: {lv[c.window_from:]}\n\n"
        f"Chart ('.' context, '#' window, one column per bar):\n{ascii_chart(c.context, c.window_from)}\n\n"
        f"Does the window form a clear, textbook {t.name}? Reply as JSON "
        '{"is_pattern": true|false, "confidence": 0..1, "reason": "<one short sentence>"}.'
    )


# ------------------------------------------------------------------ candidates
def _load_series(fixtures: Path, timeframes: tuple[str, ...]) -> dict[tuple[str, str], object]:
    prov = FixtureProvider(fixtures)
    out = {}
    for tf in timeframes:
        for f in sorted((fixtures / "ohlcv").glob(f"*_{tf}.json")):
            pool = f.name.rsplit("_", 1)[0]
            o = prov.get_ohlcv(pool, tf, limit=1000)
            if o is not None and len(o) >= 100:
                out[(pool, tf)] = o
    return out


def collect_candidates(fixtures: Path, per_template: int = 16, timeframes: tuple[str, ...] = ("15m", "1h"),
                       template_ids: list[str] | None = None) -> list[Candidate]:
    """Every non-overlapping window the engine accepts, spread over the similarity range (≤ per_template each)."""
    lib = default_library()
    series = _load_series(fixtures, timeframes)
    out: list[Candidate] = []
    for t in lib.list():
        if template_ids and t.id not in template_ids:
            continue
        q = np.array(t.points)
        hits = []
        for (pool, tf), o in series.items():
            data = o.volume if t.default_series == "volume" else o.close
            for end in range(84, len(data) + 1, STEP):
                best = None
                for k in SCALES:
                    n = round(WB * k)
                    cand = data[end - n:end]
                    s = pattern_similarity(q, cand, "dtw", 0.1)
                    if s is None or s < t.default_min_similarity:
                        continue
                    st = validate_structure(t.id, cand)
                    if st.ok is False:
                        continue
                    if best is None or s > best[0]:
                        best = (s, n, st)
                if best:
                    hits.append((best[0], pool, tf, end, best[1], best[2]))
        hits.sort(key=lambda h: -h[0])
        distinct: list = []
        for h in hits:
            if all(c[1] != h[1] or c[2] != h[2] or abs(c[3] - h[3]) >= WB for c in distinct):
                distinct.append(h)
        if len(distinct) > per_template:  # spread over the similarity range, not just the top
            idx = np.unique(np.linspace(0, len(distinct) - 1, per_template).round().astype(int))
            distinct = [distinct[i] for i in idx]
        for s, pool, tf, end, n, st in distinct:
            o = series[(pool, tf)]
            data = o.volume if t.default_series == "volume" else o.close
            start = max(0, end - n - CONTEXT)
            out.append(Candidate(t.id, pool, tf, int(o.ts[end - 1]), n, round(float(s), 4),
                                 [float(x) for x in data[start:end]], end - n - start,
                                 checks=[{"name": c.name, "value": c.value, "threshold": c.threshold} for c in st.checks]))
    return out


def human_candidates(fixtures: Path) -> list[Candidate]:
    """The 65 human-reviewed windows, rebuilt from fixtures, to score the judge."""
    prov, lib = FixtureProvider(fixtures), default_library()
    out = []
    for r in json.loads((fixtures / "labels" / "pattern_review.json").read_text()):
        t = lib.get(r["template"])
        o = prov.get_ohlcv(r["pool"], "15m", limit=r["bars"] + CONTEXT, before_ts=r["end_ts"] + 1)
        data = o.volume if t.default_series == "volume" else o.close
        ctx = min(CONTEXT, len(data) - r["bars"])
        out.append(Candidate(t.id, r["pool"], "15m", r["end_ts"], r["bars"], r.get("similarity"),
                             [float(x) for x in data[-(r["bars"] + ctx):]], ctx, human=bool(r["real"])))
    return out


# ------------------------------------------------------------------ judge
class Judge(Protocol):
    model: str

    def judge(self, system: str, user: str) -> tuple[dict, float]: ...


class OpenRouterJudge:
    """Chat completions on OpenRouter with JSON-schema output; returns (verdict, cost in USD)."""

    def __init__(self, api_key: str, model: str, base_url: str = "https://openrouter.ai/api/v1",
                 http: httpx.Client | None = None, timeout_s: float = 90.0):
        self.model, self.base_url = model, base_url.rstrip("/")
        self._http = http or httpx.Client(timeout=timeout_s)
        self._headers = {"Authorization": f"Bearer {api_key}", "X-Title": "sol-core pattern review"}

    def judge(self, system: str, user: str) -> tuple[dict, float]:
        body = {
            "model": self.model, "temperature": 0, "max_tokens": 1500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "verdict", "schema": SCHEMA, "strict": True}},
            "reasoning": {"enabled": False},
            "usage": {"include": True},
        }
        r = self._http.post(f"{self.base_url}/chat/completions", headers=self._headers, json=body)
        r.raise_for_status()
        data = r.json()
        cost = float((data.get("usage") or {}).get("cost") or 0.0)
        content = data["choices"][0]["message"]["content"] or ""
        start, end = content.find("{"), content.rfind("}")
        verdict = json.loads(content[start:end + 1])
        if not isinstance(verdict.get("is_pattern"), bool):
            raise ValueError(f"bad verdict: {content[:200]}")
        return verdict, cost


def run_review(cands: list[Candidate], judge: Judge, budget_usd: float, workers: int = 6) -> tuple[list[dict], float]:
    lib = default_library()
    spent, lock, rows = 0.0, threading.Lock(), []

    def one(c: Candidate) -> None:
        nonlocal spent
        with lock:
            if spent >= budget_usd:
                return
        try:
            verdict, cost = judge.judge(SYSTEM, build_prompt(lib.get(c.template), c))
            err = None
        except (httpx.HTTPError, ValueError, KeyError, json.JSONDecodeError) as e:
            verdict, cost, err = {}, 0.0, f"{type(e).__name__}: {str(e)[:200]}"
        row = {k: v for k, v in asdict(c).items() if k not in ("context", "checks")}
        row.update(verdict=verdict.get("is_pattern"), confidence=verdict.get("confidence"),
                   reason=verdict.get("reason"), error=err, cost=cost)
        with lock:
            spent += cost
            rows.append(row)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, cands))
    return rows, spent


# ------------------------------------------------------------------ analysis
def judge_agreement(rows: list[dict]) -> dict:
    pairs = [(r["human"], r["verdict"]) for r in rows if r["human"] is not None and r["verdict"] is not None]
    if not pairs:
        return {"n": 0}
    h = np.array([p[0] for p in pairs], dtype=float)
    j = np.array([p[1] for p in pairs], dtype=float)
    acc = float(np.mean(h == j))
    pe = float(h.mean() * j.mean() + (1 - h.mean()) * (1 - j.mean()))
    kappa = (acc - pe) / (1 - pe) if pe < 1 else 0.0
    tp = float(np.sum((h == 1) & (j == 1)))
    return {"n": len(pairs), "accuracy": round(acc, 3), "kappa": round(kappa, 3),
            "judge_precision_vs_human": round(tp / j.sum(), 3) if j.sum() else None,
            "judge_recall_vs_human": round(tp / h.sum(), 3) if h.sum() else None}


def recommend(rows: list[dict], min_n: int = 5, min_precision: float = 0.7) -> dict[str, dict]:
    """Per template: LLM precision on accepted windows, and the lowest similarity cut-off (≥ the current threshold)
    at which precision reaches min_precision with at least min_n windows. No such cut-off -> stays beta."""
    lib = default_library()
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["human"] is None and r["verdict"] is not None:
            by[r["template"]].append(r)
    out = {}
    for tid, rs in by.items():
        rs = sorted(rs, key=lambda r: -(r["similarity"] or 0))
        yes = sum(r["verdict"] for r in rs)
        best = None
        for i in range(min_n, len(rs) + 1):  # top-i windows by similarity
            p = sum(r["verdict"] for r in rs[:i]) / i
            if p >= min_precision:
                best = (rs[i - 1]["similarity"], i, p)
        current = lib.get(tid).default_min_similarity
        rec = {"n": len(rs), "llm_yes": yes, "precision": round(yes / len(rs), 3), "current_threshold": current}
        if best:
            thr = max(current, round(float(np.floor(best[0] * 100) / 100), 2))
            rec.update(status="stable", threshold=thr, kept=best[1], precision_at_threshold=round(best[2], 3))
        else:
            rec.update(status="beta", threshold=current)
        out[tid] = rec
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen/qwen4-35b-a3b:tee")
    ap.add_argument("--budget", type=float, default=2.5, help="stop scheduling new calls once this many USD are spent")
    ap.add_argument("--per-template", type=int, default=16)
    ap.add_argument("--fixtures", default=str(Path(__file__).resolve().parents[2] / "fixtures"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=None, help="only the first N windows (smoke test)")
    ap.add_argument("--candidates", default=None, help="load windows from this JSON instead of scanning fixtures")
    ap.add_argument("--dump-candidates", default=None, help="scan fixtures, write the windows to this JSON and exit")
    a = ap.parse_args()
    fx = Path(a.fixtures)
    if a.candidates:
        cands = [Candidate(**c) for c in json.loads(Path(a.candidates).read_text())]
    else:
        cands = human_candidates(fx) + collect_candidates(fx, a.per_template)
    if a.dump_candidates:
        Path(a.dump_candidates).write_text(json.dumps([asdict(c) for c in cands]))
        print(f"{len(cands)} windows -> {a.dump_candidates}")
        return
    key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("LLM_API_KEY")
    if not key:
        raise SystemExit("set OPENROUTER_API_KEY")
    if a.limit:
        cands = cands[: a.limit]
    print(f"{len(cands)} windows to judge with {a.model} (budget ${a.budget})", flush=True)
    rows, spent = run_review(cands, OpenRouterJudge(key, a.model), a.budget, a.workers)
    report = {"model": a.model, "prompt_version": PROMPT_VERSION, "spent_usd": round(spent, 4),
              "errors": sum(r["error"] is not None for r in rows), "agreement_with_humans": judge_agreement(rows),
              "recommendations": recommend(rows), "rows": rows}
    out = Path(a.out) if a.out else fx / "labels" / "llm_review.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=1))
    print("->", out)


if __name__ == "__main__":
    main()

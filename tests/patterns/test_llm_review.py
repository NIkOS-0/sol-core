import json
from pathlib import Path

import httpx
import respx

from sol_core.patterns.library import default_library
from sol_core.patterns.llm_review import (
    RULES,
    Candidate,
    OpenRouterJudge,
    ascii_chart,
    build_prompt,
    human_candidates,
    judge_agreement,
    recommend,
    run_review,
)

FIX = Path(__file__).resolve().parents[2] / "fixtures"


def cand(template="double_top", sim=0.9, human=None, n=40):
    ctx = [1.0 + (i % 7) * 0.01 for i in range(n)]
    return Candidate(template, "POOL", "15m", 1, n - 10, sim, ctx, 10, human=human)


def test_rules_cover_every_template():
    assert set(RULES) == set(default_library().ids())


def test_ascii_chart_marks_window():
    rows = ascii_chart([1, 2, 3, 4, 5, 6], window_from=3).split("\n")
    assert len(rows) == 12 and "".join(rows).count(".") == 3 and "".join(rows).count("#") == 3


def test_prompt_has_rules_and_window_but_not_our_scores():
    c = cand()
    p = build_prompt(default_library().get("double_top"), c)
    assert RULES["double_top"] in p and "bars 11-40" in p and "0.9" not in p and "similarity" not in p


@respx.mock
def test_openrouter_judge_request_and_cost():
    route = respx.post("https://openrouter.ai/api/v1/chat/completions").mock(return_value=httpx.Response(200, json={
        "choices": [{"message": {"content": '{"is_pattern": true, "confidence": 0.8, "reason": "clear M"}'}}],
        "usage": {"cost": 0.0012}}))
    verdict, cost = OpenRouterJudge("k", "qwen/x").judge("sys", "user")
    body = json.loads(route.calls[0].request.content)
    assert verdict["is_pattern"] is True and cost == 0.0012
    assert body["response_format"]["type"] == "json_schema" and body["usage"] == {"include": True}
    assert route.calls[0].request.headers["authorization"] == "Bearer k"


class FakeJudge:
    model = "fake"

    def __init__(self, cost=1.0, answer=True):
        self.cost, self.answer, self.calls = cost, answer, 0

    def judge(self, system, user):
        self.calls += 1
        return {"is_pattern": self.answer, "confidence": 0.9, "reason": "x"}, self.cost


def test_run_review_stops_at_budget():
    rows, spent = run_review([cand() for _ in range(10)], FakeJudge(cost=1.0), budget_usd=2.0, workers=1)
    assert len(rows) == 2 and spent == 2.0 and rows[0]["verdict"] is True and "context" not in rows[0]


def test_judge_errors_are_recorded_not_raised():
    class Broken(FakeJudge):
        def judge(self, system, user):
            raise ValueError("no json")
    rows, _ = run_review([cand()], Broken(), 1.0)
    assert rows[0]["verdict"] is None and rows[0]["error"].startswith("ValueError")


def test_agreement_perfect_and_opposite():
    same = [{"human": h, "verdict": h} for h in (True, False, True, False)]
    assert judge_agreement(same)["kappa"] == 1.0
    opp = [{"human": h, "verdict": not h} for h in (True, False, True, False)]
    assert judge_agreement(opp)["accuracy"] == 0.0


def test_recommend_raises_threshold_to_where_precision_holds():
    sims = [0.95, 0.94, 0.93, 0.92, 0.91, 0.85, 0.84, 0.83]
    verdicts = [True, True, True, True, True, False, False, False]
    rows = [{"template": "double_top", "human": None, "similarity": s, "verdict": v} for s, v in zip(sims, verdicts, strict=True)]
    rec = recommend(rows)["double_top"]
    assert rec["status"] == "stable" and rec["threshold"] == 0.84 and rec["kept"] == 7 and rec["precision"] == 0.625


def test_recommend_keeps_beta_when_judge_rejects():
    rows = [{"template": "double_top", "human": None, "similarity": 0.9, "verdict": False} for _ in range(8)]
    assert recommend(rows)["double_top"]["status"] == "beta"


def test_human_candidates_rebuilt_from_fixtures():
    hc = human_candidates(FIX)
    assert len(hc) == 65 and all(c.human is not None for c in hc)
    assert all(len(c.context) - c.window_from == c.bars for c in hc)

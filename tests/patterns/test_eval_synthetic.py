from sol_core.patterns.eval_synthetic import evaluate


def test_synthetic_recall_and_fpr():
    # Small, fixed-seed version of `python -m sol_core.patterns.eval_synthetic` (pooled 3×400 nulls: all FPR ≤ 0.05).
    report = evaluate(n_planted=30, n_null=200, seed=1)
    for tid, r in report["per_template"].items():
        assert r["recall"] >= 0.8, (tid, r)
        assert r["fpr_random_walk"] <= 0.07, (tid, r)

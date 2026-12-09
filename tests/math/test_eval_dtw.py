import json

import numpy as np

from sol_core.math.eval_dtw import auc, evaluate_labels
from tests.data.test_fixture_provider import ROOT


def test_auc_perfect():
    assert auc([0.9, 0.8], [0.1, 0.2]) == 1.0


def test_auc_random():
    assert auc([0.5], [0.5]) == 0.5


def test_auc_inverted():
    assert auc([0.1], [0.9]) == 0.0


def test_evaluate_labels_reports_per_template(tmp_path):
    labels = [{"template": "v_recovery", "pool": "P1", "timeframe": "1h", "end_ts": 300, "label": 1, "window_bars": 3}]
    f = tmp_path / "labels.json"
    f.write_text(json.dumps(labels))
    report = evaluate_labels(f, ROOT, algorithm="pearson")
    assert report["skipped"] == 0 and report["per_template"]["v_recovery"]["n_pos"] == 1
    assert np.isnan(report["overall_auc"])  # no negatives → undefined

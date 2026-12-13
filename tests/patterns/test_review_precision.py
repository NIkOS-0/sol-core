"""In-sample check against the human review (fixtures/labels/pattern_review.json).

These windows were used to tune the rules, so this is NOT an unbiased precision estimate — it pins the tuning so a
later change can't silently undo it. Out-of-sample validation needs freshly recorded fixtures.
"""

import json
from collections import defaultdict
from pathlib import Path

import pytest

from sol_core.data.fixtures import FixtureProvider
from sol_core.patterns.library import default_library
from sol_core.patterns.structure import validate_structure

ROOT = Path(__file__).resolve().parents[2]
LABELS = json.loads((ROOT / "fixtures" / "labels" / "pattern_review.json").read_text())


def still_accepted():
    prov, lib = FixtureProvider(ROOT / "fixtures"), default_library()
    out = defaultdict(lambda: [0, 0])  # template -> [accepted_real, accepted_total]
    for r in LABELS:
        t = lib.get(r["template"])
        o = prov.get_ohlcv(r["pool"], "15m", limit=r["bars"], before_ts=r["end_ts"] + 1)
        x = o.volume if t.default_series == "volume" else o.close
        if validate_structure(t.id, x).ok is not False:
            out[t.id][0] += r["real"]
            out[t.id][1] += 1
    return out


@pytest.mark.parametrize("tid", ["volume_spike", "steady_uptrend", "pump_and_dump", "breakout_after_consolidation",
                                 "v_recovery", "rounded_top"])
def test_stable_templates_in_sample_precision(tid):
    real, total = still_accepted()[tid]
    assert total >= 3 and real / total >= 0.8, (tid, real, total)


def test_tuning_keeps_most_real_windows():
    acc = still_accepted()
    kept_real = sum(v[0] for v in acc.values())
    assert kept_real >= 0.85 * sum(r["real"] for r in LABELS)


def test_beta_templates_flagged():
    lib = default_library()
    beta = {t.id for t in lib.list() if t.status == "beta"}
    assert {"double_bottom", "accumulation_range", "bull_flag", "cup_and_handle"} <= beta
    assert not beta & {"volume_spike", "steady_uptrend", "pump_and_dump", "breakout_after_consolidation", "v_recovery", "rounded_top"}
    assert lib.get("double_bottom").review == "1/5"

import itertools

import numpy as np
import pytest

from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library

IDS = {"double_bottom", "cup_and_handle", "bull_flag", "accumulation_range", "breakout_after_consolidation",
       "v_recovery", "pump_and_dump", "steady_uptrend", "rounded_top", "volume_spike",
       # v0.1.1: classic chart patterns (smart-trade.news list)
       "double_top", "triple_bottom", "triple_top", "inverse_head_and_shoulders", "head_and_shoulders",
       "bull_rectangle", "bear_rectangle", "bear_flag", "bull_pennant", "bear_pennant", "inverted_cup_and_handle",
       "symmetrical_triangle", "rising_wedge", "falling_wedge"}


def test_ids_exact():
    assert set(default_library().ids()) == IDS


def test_all_64_points():
    assert all(len(t.points) == 64 for t in default_library().list())


def test_volume_spike_series():
    assert default_library().get("volume_spike").default_series == "volume"


def test_unknown_id_keyerror():
    with pytest.raises(KeyError):
        default_library().get("nope")


def test_templates_distinct():
    ts = default_library().list()
    for a, b in itertools.combinations(ts, 2):
        assert pattern_similarity(np.array(a.points), np.array(b.points), "dtw") < 0.95, (a.id, b.id)

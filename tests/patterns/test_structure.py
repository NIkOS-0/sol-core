import numpy as np
import pytest

from sol_core.patterns.library import default_library
from sol_core.patterns.structure import VALIDATED, validate_structure
from sol_core.patterns.synthetic import plant, random_walk, to_price

LIB = default_library()
PRICE_IDS = [i for i in VALIDATED if i != "volume_spike"]


def amp(tid):
    # volume moves are multiplicative and large; a 30% move is not a "spike"
    return 5.0 if tid == "volume_spike" else 0.3


def clean(tid, amplitude=None):
    return to_price(LIB.get(tid).points, 1.0, amplitude or amp(tid))


def test_all_templates_have_validators():
    assert set(VALIDATED) == set(LIB.ids())


@pytest.mark.parametrize("tid", list(VALIDATED))
def test_clean_template_passes(tid):
    r = validate_structure(tid, clean(tid))
    assert r.ok is True, [c for c in r.checks if not c.ok]


@pytest.mark.parametrize("tid", list(VALIDATED))
def test_noisy_planted_mostly_passes(tid):
    rng = np.random.default_rng(42)
    ok = sum(validate_structure(tid, plant(LIB.get(tid).points, 64, amp(tid), 0.004, 0.2, rng)).ok is True for _ in range(30))
    assert ok >= 24, ok


@pytest.mark.parametrize("tid", PRICE_IDS)
def test_random_walks_rarely_pass(tid):
    rng = np.random.default_rng(7)
    fp = sum(validate_structure(tid, random_walk(64, rng)).ok is True for _ in range(200))
    assert fp / 200 <= 0.15, fp


@pytest.mark.parametrize("tid,other", [("double_bottom", "v_recovery"), ("double_bottom", "pump_and_dump"),
                                       ("pump_and_dump", "steady_uptrend"), ("cup_and_handle", "v_recovery"),
                                       ("bull_flag", "steady_uptrend"), ("v_recovery", "double_bottom"),
                                       ("double_top", "double_bottom"), ("double_bottom", "double_top"),
                                       ("triple_bottom", "double_bottom"), ("triple_top", "triple_bottom"),
                                       ("inverse_head_and_shoulders", "triple_bottom"), ("head_and_shoulders", "inverse_head_and_shoulders"),
                                       ("head_and_shoulders", "triple_top"), ("bull_rectangle", "bear_rectangle"),
                                       ("bull_rectangle", "steady_uptrend"), ("bear_flag", "bull_flag"),
                                       ("bull_pennant", "bull_flag"), ("bull_pennant", "bear_pennant"),
                                       ("inverted_cup_and_handle", "cup_and_handle"), ("symmetrical_triangle", "accumulation_range"),
                                       ("rising_wedge", "steady_uptrend"), ("rising_wedge", "falling_wedge"),
                                       ("falling_wedge", "rising_wedge"), ("symmetrical_triangle", "rising_wedge")])
def test_other_shapes_rejected(tid, other):
    assert validate_structure(tid, clean(other)).ok is False


def test_checks_carry_values():
    r = validate_structure("double_bottom", clean("double_bottom"))
    names = {c.name for c in r.checks}
    assert {"bottoms_equal", "neckline_rise", "breakout"} <= names and all(c.value is not None for c in r.checks)


def test_unknown_template_not_applicable():
    assert validate_structure("nope", np.ones(64)).ok is None


def test_too_short_is_none():
    assert validate_structure("double_bottom", np.ones(5)).ok is None

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_windows_resolve_in_fixtures():
    spec = importlib.util.spec_from_file_location("mk", ROOT / "scripts" / "make_dtw_labeler.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    w = mk.build_windows(ROOT / "fixtures")
    assert len(w) == 60 and {x["template"] for x in w} == set(mk.TEMPLATES)
    from sol_core.data.fixtures import FixtureProvider
    p = FixtureProvider(ROOT / "fixtures")
    o = p.get_ohlcv(w[0]["pool"], "15m", limit=64, before_ts=w[0]["end_ts"] + 1)
    assert len(o) == 64 and [round(float(x), 10) for x in o.close] == w[0]["series"]

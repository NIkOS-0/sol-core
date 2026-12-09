import json

from sol_core.data.scrub import scrub


def test_scrub_removes_api_key():
    data = {"url": "https://x?x_cg_pro_api_key=CG-SECRET", "headers": {"x-cg-pro-api-key": "CG-SECRET"}}
    out = scrub(data, ["CG-SECRET"])
    assert "CG-SECRET" not in json.dumps(out)


def test_scrub_masks_key_fields_without_known_secret():
    out = scrub({"nested": [{"api_key": "abc"}]}, [])
    assert out == {"nested": [{"api_key": "***"}]}


def test_scrub_keeps_other_values():
    assert scrub({"price": "1.5", "n": 3}, ["CG-SECRET"]) == {"price": "1.5", "n": 3}

import json
from pathlib import Path

import pytest

from sol_core.api.schemas import CompileResult, PatternTemplateOut
from sol_core.engine.results import SearchResult

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "samples"


@pytest.mark.parametrize("name", ["sample_search_result.json", "sample_search_result_hybrid.json"])
def test_samples_validate(name):
    r = SearchResult.model_validate_json((SAMPLES / name).read_text())
    assert len(r.stages) == 9 and r.matches


def test_sample_has_unknowns_and_exclusions():
    r = SearchResult.model_validate_json((SAMPLES / "sample_search_result.json").read_text())
    assert any(m.status == "match_with_unknowns" for m in r.matches) and len(r.exclusions_sample) >= 3


def test_compile_and_templates_validate():
    CompileResult.model_validate_json((SAMPLES / "sample_compile_result.json").read_text())
    assert len([PatternTemplateOut.model_validate(t) for t in json.loads((SAMPLES / "sample_pattern_templates.json").read_text())]) == 10

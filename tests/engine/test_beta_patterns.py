from sol_core.compiler.prompt import build_system_prompt
from sol_core.dsl.models import Query
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library
from tests.engine.test_cascade_patterns import executor, walk


def test_beta_pattern_warning():
    r = executor({"A": walk(1)}).execute(Query.model_validate(
        {"mode": "pattern", "patterns": [{"source": "library", "library_id": "double_bottom"}]}))
    assert "beta_pattern:double_bottom" in r.warnings


def test_stable_pattern_no_warning():
    r = executor({"A": walk(1)}).execute(Query.model_validate(
        {"mode": "pattern", "patterns": [{"source": "library", "library_id": "pump_and_dump"}]}))
    assert not any(w.startswith("beta_pattern") for w in r.warnings)


def test_prompt_marks_beta_patterns():
    p = build_system_prompt(default_registry(), default_library())
    line = [x for x in p.splitlines() if x.startswith("- double_bottom")][0]
    assert "BETA" in line and "1/5" in line
    assert "BETA" not in [x for x in p.splitlines() if x.startswith("- pump_and_dump")][0]

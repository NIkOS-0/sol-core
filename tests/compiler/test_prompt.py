import pytest

from sol_core.compiler.examples import EXAMPLES
from sol_core.compiler.prompt import CompilerOutput, build_system_prompt, compiler_output_schema
from sol_core.compiler.validate import semantic_errors
from sol_core.metrics.catalog import default_registry
from sol_core.patterns.library import default_library


@pytest.fixture
def reg():
    return default_registry(available_extras={"holders_count"})


@pytest.fixture
def lib():
    return default_library()


def test_prompt_lists_all_metrics_and_patterns(reg, lib):
    p = build_system_prompt(reg, lib)
    assert all(m.id in p for m in reg.list()) and all(i in p for i in lib.ids())


def test_prompt_marks_unavailable(reg, lib):
    p = build_system_prompt(reg, lib)
    line = [x for x in p.splitlines() if x.startswith("- top10_holders_pct")][0]
    assert "UNAVAILABLE" in line


def test_prompt_states_fdv_rule(reg, lib):
    assert "FDV" in build_system_prompt(reg, lib)


def test_examples_cover_required_cases():
    assert len(EXAMPLES) >= 6
    kinds = {e["kind"] for e in EXAMPLES}
    assert {"spec_example", "rsi", "pattern", "hybrid", "big_volume", "unresolved"} <= kinds


def test_examples_validate(reg, lib):
    for e in EXAMPLES:
        out = CompilerOutput.model_validate(e["output"])
        if out.query is not None:
            assert semantic_errors(out.query, default_registry(available_extras={"holders_count", "top10_holders_pct", "gt_score"}), lib, e["text"]) == []


def test_schema_has_query():
    assert "query" in compiler_output_schema()["properties"]

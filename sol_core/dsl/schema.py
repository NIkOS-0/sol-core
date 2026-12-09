"""JSON Schema export for LLM structured output."""

from sol_core.dsl.models import Query


def query_json_schema() -> dict:
    return Query.model_json_schema()

"""Natural language -> validated Query. One retry with the error list, then a clear failure."""

from __future__ import annotations

import json

from pydantic import ValidationError

from sol_core.api.schemas import CompileResult
from sol_core.compiler.llm import LLMClient
from sol_core.compiler.prompt import CompilerOutput, build_system_prompt, compiler_output_schema
from sol_core.compiler.validate import semantic_errors
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary


def _errors_of(exc: ValidationError) -> list[str]:
    return [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()[:10]]


class QueryCompiler:
    def __init__(self, registry: MetricRegistry, library: PatternLibrary, client: LLMClient, max_retries: int = 1):
        self.registry, self.library, self.client, self.max_retries = registry, library, client, max_retries
        self._system = build_system_prompt(registry, library)
        self._schema = compiler_output_schema()

    def _attempt(self, text: str, user: str) -> tuple[CompilerOutput | None, list[str]]:
        raw = self.client.complete_json(self._system, user, self._schema)
        try:
            out = CompilerOutput.model_validate(json.loads(raw))
        except json.JSONDecodeError as e:
            return None, [f"output is not valid JSON: {e.msg}"]
        except ValidationError as e:
            return None, _errors_of(e)
        if out.query is None:
            return out, []
        return out, semantic_errors(out.query, self.registry, self.library, text)

    def compile(self, text: str) -> CompileResult:
        user = text
        errors: list[str] = []
        for _ in range(self.max_retries + 1):
            out, errors = self._attempt(text, user)
            if not errors and out is not None:
                return CompileResult(query=out.query, assumptions=out.assumptions, unresolved=out.unresolved, errors=[],
                                     model=self.client.model)
            user = f"{text}\n\nYour previous output had errors:\n" + "\n".join(f"- {e}" for e in errors) + "\nReturn corrected JSON."
        return CompileResult(query=None, assumptions=[], unresolved=[], errors=errors, model=self.client.model)

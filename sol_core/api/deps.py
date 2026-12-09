"""Dependency bundle shared by both products' backends."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from sol_core.compiler.compiler import QueryCompiler
from sol_core.compiler.llm import LLMClient
from sol_core.data.provider import DataProvider
from sol_core.engine.cascade import SearchExecutor
from sol_core.metrics.catalog import CONFIRMED_EXTRAS, default_registry
from sol_core.metrics.registry import MetricRegistry
from sol_core.patterns.library import PatternLibrary, default_library


@dataclass
class CoreDeps:
    registry: MetricRegistry
    library: PatternLibrary
    provider: DataProvider
    executor: SearchExecutor
    compiler: QueryCompiler | None


def build_core_deps(provider: DataProvider, llm: LLMClient | None, available_extras: Collection[str] = CONFIRMED_EXTRAS,
                    ohlcv_fetch_cap: int = 40) -> CoreDeps:
    reg, lib = default_registry(available_extras), default_library()
    return CoreDeps(
        registry=reg,
        library=lib,
        provider=provider,
        executor=SearchExecutor(reg, provider, patterns=lib, ohlcv_fetch_cap=ohlcv_fetch_cap),
        compiler=QueryCompiler(reg, lib, llm) if llm is not None else None,
    )

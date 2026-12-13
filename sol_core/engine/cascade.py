"""Search cascade: cheap stages first, expensive data only for survivors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

import sol_core
from sol_core.data.provider import DataProvider
from sol_core.data.types import PoolSnapshot
from sol_core.dsl.models import Condition, ConditionGroup, Query
from sol_core.engine.evaluate import COST_ORDER, combine, evaluate_condition, evaluate_group, metric_cost
from sol_core.engine.explain import exclusion_reason
from sol_core.engine.ranking import analytics_match, data_coverage, final_score, soft_weight, sort_matches
from sol_core.engine.results import ConditionResult, Exclusion, Match, PatternResult, SearchResult, StageCount, Status
from sol_core.engine.validate import query_errors
from sol_core.errors import BudgetExhausted, InvalidParams, InvalidQuery, UnknownMetric
from sol_core.metrics.registry import MetricContext, MetricRegistry

SCORE_KEYS = ("final_score", "pattern_similarity", "analytics_match")


def _leaves(g: ConditionGroup):
    for it in g.items:
        if isinstance(it, Condition):
            yield it
        else:
            yield from _leaves(it)


@dataclass
class _Item:
    node: Condition | ConditionGroup
    path: str
    required: bool
    cost: str


@dataclass
class _Cand:
    snap: PoolSnapshot
    ctx: MetricContext
    conds: list[ConditionResult] = field(default_factory=list)
    pats: list[PatternResult] = field(default_factory=list)
    unknown_required: bool = False


class SearchExecutor:
    def __init__(
        self,
        registry: MetricRegistry,
        provider: DataProvider,
        patterns=None,
        ohlcv_fetch_cap: int = 40,
        priority: Literal["interactive", "background"] = "interactive",
        prefilter: bool = True,
        stale_after_s: float | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.registry, self.provider, self.patterns = registry, provider, patterns
        self.ohlcv_fetch_cap, self.priority, self.prefilter = ohlcv_fetch_cap, priority, prefilter
        self.stale_after_s, self.clock = stale_after_s, clock

    # ---- helpers
    def _items(self, q: Query) -> list[_Item]:
        if q.filters is None:
            return []
        if q.filters.op == "AND":
            nodes = [(n, f"filters.items[{i}]") for i, n in enumerate(q.filters.items)]
        else:
            nodes = [(q.filters, "filters")]
        return [_Item(n, p, n.required if isinstance(n, Condition) else True, metric_cost(n, self.registry)) for n, p in nodes]

    def _eval_item(self, it: _Item, ctx: MetricContext) -> tuple[Status, list[ConditionResult]]:
        if isinstance(it.node, Condition):
            r = evaluate_condition(it.node, ctx, self.registry, it.path)
            return r.status, [r]
        status, leaves = evaluate_group(it.node, ctx, self.registry, it.path)
        return status, leaves

    def _apply(self, items: list[_Item], cands: list[_Cand], stage: str, q: Query, excl: list[Exclusion]) -> list[_Cand]:
        keep: list[_Cand] = []
        for c in cands:
            statuses: list[Status] = []
            for it in items:
                st, leaves = self._eval_item(it, c.ctx)
                c.conds.extend(leaves)
                if it.required:
                    statuses.append(st)
            status = combine("AND", statuses) if statuses else "pass"
            if status == "fail" or (status == "unknown" and q.missing_data_policy == "exclude"):
                excl.append(Exclusion(pool_address=c.snap.pool_address, symbol=c.snap.symbol, stage=stage,
                                      reason=exclusion_reason(c.conds)))
                continue
            c.unknown_required = c.unknown_required or status == "unknown"
            keep.append(c)
        return keep

    def _rank_value(self, q: Query, m: Match, c: _Cand) -> float | None:
        by = q.ranking.by
        if by in SCORE_KEYS:
            return getattr(m, by)
        try:
            p = self.registry.validate_params(by, dict(q.ranking.params))
            return self.registry.get(by).compute(c.ctx, p).value
        except (UnknownMetric, InvalidParams, BudgetExhausted):
            return None

    # ---- main
    def execute(self, query: Query) -> SearchResult:
        errors = query_errors(query, self.registry, self.patterns)
        if errors:
            raise InvalidQuery(errors)
        started = self.clock()
        universe = self.provider.get_universe()
        uf = query.universe_filter
        pools = universe.filter(uf.mints, uf.pool_addresses).pools if uf else universe.pools
        stages: list[StageCount] = []
        excl: list[Exclusion] = []
        warnings: list[str] = []
        not_eval = 0
        age_s = (started - universe.as_of).total_seconds()
        if self.stale_after_s is not None and age_s > self.stale_after_s:
            warnings.append(f"universe_stale:{int(age_s // 60)}m")

        def stage(name: str, n: int) -> None:
            stages.append(StageCount(name=name, count=n))

        stage("universe", len(pools))
        cands: list[_Cand] = []
        for s in pools:
            if s.price_usd is None or s.liquidity_usd is None:
                excl.append(Exclusion(pool_address=s.pool_address, symbol=s.symbol, stage="data_available",
                                      reason="missing price or liquidity"))
                continue
            ctx = MetricContext(s, universe, self.provider)
            ctx.priority = self.priority
            cands.append(_Cand(s, ctx))
        stage("data_available", len(cands))

        for leaf in _leaves(query.filters) if query.filters else []:
            try:
                floor = self.registry.get(leaf.metric).min_value
            except UnknownMetric:
                continue
            if floor is not None and leaf.op not in ("increasing", "decreasing") and any(
                    v is not None and v < floor for v in (leaf.value, leaf.value2)):
                w = f"threshold_out_of_domain:{leaf.metric}"
                if w not in warnings:
                    warnings.append(w)
        items = self._items(query)
        free_hard = [i for i in items if i.cost == "free" and i.required]
        free_soft = [i for i in items if i.cost == "free" and not i.required]
        exp_items = sorted([i for i in items if i.cost != "free"], key=lambda i: COST_ORDER[i.cost])

        cands = self._apply(free_hard, cands, "hard_snapshot", query, excl)
        stage("hard_snapshot", len(cands))
        cands = self._apply(free_soft, cands, "soft_snapshot_prerank", query, excl)
        cands.sort(key=lambda c: (-(analytics_match(c.conds) if analytics_match(c.conds) is not None else -1),
                                  -(c.snap.liquidity_usd or 0)))
        stage("soft_snapshot_prerank", len(cands))

        rank_cost = "free"
        if query.ranking.by not in SCORE_KEYS:
            try:
                rank_cost = self.registry.get(query.ranking.by).cost
            except UnknownMetric:
                rank_cost = "free"
        needs_expensive = bool(exp_items or query.patterns or rank_cost != "free")
        if needs_expensive and len(cands) > self.ohlcv_fetch_cap:
            not_eval += len(cands) - self.ohlcv_fetch_cap
            cands = cands[: self.ohlcv_fetch_cap]
        stage("ohlcv_fetch", len(cands))

        if exp_items:
            done: list[_Cand] = []
            for idx, c in enumerate(cands):
                try:
                    done.extend(self._apply(exp_items, [c], "hard_series", query, excl))
                except BudgetExhausted:
                    not_eval += len(cands) - idx
                    warnings.append("budget_exhausted")
                    break
            cands = done
        stage("hard_series", len(cands))

        if query.patterns:
            from sol_core.engine.patterns import run_pattern_stages

            for p in query.patterns:
                if p.source == "library" and self.patterns is not None and p.library_id in self.patterns.ids() \
                        and self.patterns.get(p.library_id).status == "beta":
                    warnings.append(f"beta_pattern:{p.library_id}")
            cands, pre_n, extra_not_eval, pat_warn = run_pattern_stages(self, query, cands, excl)
            not_eval += extra_not_eval
            warnings.extend(w for w in pat_warn if w not in warnings)
            stage("pattern_prefilter", pre_n)
        else:
            stage("pattern_prefilter", len(cands))
        stage("pattern_exact", len(cands))

        matches: list[Match] = []
        pairs: list[tuple[Match, _Cand]] = []
        for c in cands:
            am = analytics_match(c.conds)
            pats_ok = [p for p in c.pats if p.similarity is not None]
            w_p = sum(p.weight for p in pats_ok)
            ps = sum(p.similarity * p.weight for p in pats_ok) / w_p if w_p else None
            s = c.snap
            m = Match(
                pool_address=s.pool_address, base_token_mint=s.base_token_mint, symbol=s.symbol, name=s.name, dex=s.dex,
                status="match_with_unknowns" if c.unknown_required else "match",
                conditions=c.conds, patterns=c.pats, analytics_match=am, pattern_similarity=ps,
                final_score=final_score(am, soft_weight(c.conds), ps, w_p), rank_value=None,
                data_coverage=data_coverage(c.conds, c.pats),
                key_metrics={"price_usd": s.price_usd, "market_cap_usd": s.market_cap_usd, "fdv_usd": s.fdv_usd,
                             "liquidity_usd": s.liquidity_usd, "volume_usd_h24": s.volume_usd["h24"],
                             "buys_h24": s.buys["h24"], "sells_h24": s.sells["h24"]},
            )
            pairs.append((m, c))
        if query.ranking.by == "final_score" and pairs and all(m.final_score is None for m, _ in pairs):
            warnings.append("ranking_fallback_liquidity")
            for m, c in pairs:
                m.rank_value = c.snap.liquidity_usd
            order = "desc"
        else:
            for m, c in pairs:
                m.rank_value = self._rank_value(query, m, c)
            order = query.ranking.order
        matches = sort_matches([m for m, _ in pairs], order)[: query.limit]
        stage("ranked", len(matches))

        calls = sum(c.ctx.ohlcv_calls + c.ctx.token_info_calls for c in cands)
        sources = ["coingecko:megafilter"]
        if any(c.ctx.ohlcv_calls for c in cands):
            sources.append("coingecko:ohlcv")
        if any(c.ctx.token_info_calls for c in cands):
            sources.append("coingecko:token_info")
        return SearchResult(
            query=query, matches=matches, stages=stages, exclusions_sample=excl[:20], not_evaluated_budget=not_eval,
            warnings=warnings, as_of=started, universe_as_of=universe.as_of, data_sources=sources, calls_used=calls,
            core_version=sol_core.__version__,
        )

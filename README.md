# sol-core

**Behavioral search engine core for Solana markets.** You describe what a token should be *doing*, either in plain language or as a small JSON query. `sol-core` checks every condition against CoinGecko on-chain data with deterministic math, ranks the matches, and returns the evidence behind each one.

> **[v0.1.1](https://github.com/NIkOS-0/sol-core/tree/v0.1.1)**, built during the CoinGecko × Superteam **Long Tail** hackathon (Dec 2026). MIT-licensed engine shared by
> [SolanaScope](https://github.com/NIkOS-0/SolanaScope) (web, Analytics track) and [Solana Surf](https://github.com/NIkOS-0/SolanaSurf) (Android, Seeker track).

---

## What goes in, what comes out

```
 INPUT                                  sol-core                                   OUTPUT
 ─────                                  ────────                                   ──────
 "tokens with big volume but price  ──► compiler (LLM → validated DSL) ──────────► CompileResult
  barely moved, liquidity > 50k"         never sees market data                     query + assumptions + unresolved

 Query (JSON DSL)                   ──► cascade over the Solana universe ────────► SearchResult
  filters · patterns · ranking            free metrics → token info → OHLCV          matches, each with per-condition
                                          → shape similarity → structure checks      evidence (actual value, unit, source,
                                                                                     time), scores, cascade stage counts,
 CoinGecko on-chain API (your key)  ──► data layer: universe, OHLCV, token info      exclusion reasons, warnings, credits
  or recorded fixtures (offline)          cache + credit/RPM budget governor
```

The two inputs are separate: compiling text gives you a `Query` that you can inspect and edit before you execute it.

---

## Input 1: natural language → `POST /search/compile`

**Request**

```json
{ "text": "tokens with big volume but price barely moved in the last hour" }
```

`text`: 3–1000 characters, in any language (the eval set includes Russian).

**Response: `CompileResult`**

| Field | Type | Meaning |
|---|---|---|
| `query` | `Query \| null` | Validated DSL, or `null` if nothing usable could be compiled |
| `assumptions` | `string[]` | Every vague word that was turned into a number, spelled out |
| `unresolved` | `string[]` | Concepts no metric covers (e.g. "social sentiment"); they are left out of the query, not guessed |
| `errors` | `string[]` | Validation errors left after one retry (non-empty only when `query` is `null`) |
| `model` | `string` | LLM model id that produced it |

Example response shape (this is the compiler's few-shot format; real output depends on the configured model):

```json
{
  "query": {
    "mode": "analytics",
    "filters": {"op": "AND", "items": [
      {"metric": "relative_volume", "op": "gte", "value": 3, "params": {"window": "h1", "baseline": "h24"}},
      {"metric": "price_change_pct", "op": "between", "value": -5, "value2": 5, "params": {"window": "h1"}}
    ]},
    "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"}
  },
  "assumptions": [
    "'big volume' read as 1h volume ≥ 3× the previous hourly average",
    "'price barely moved' read as 1h price change between -5% and +5%"
  ],
  "unresolved": [],
  "errors": [],
  "model": "deepseek/deepseek-v4.1-flash-1017"
}
```

What the compiler guarantees:
- Only metric ids and parameters from the catalog are accepted. A metric that is unknown or unavailable makes the result invalid.
- **Market cap is never replaced by FDV.** `fdv_usd` is allowed only if the text explicitly says "FDV" or "fully diluted".
- Beta chart patterns are used only when the user names them, and then an explicit caveat is added to `assumptions`.
- Invalid output (bad JSON, schema or semantics) gets exactly one retry with the error list attached.
- If the LLM is unreachable or not configured, the endpoint returns **503 `llm_unavailable`**. `/search/execute` keeps working.

---

## Input 2: the query DSL → `POST /search/execute`

**Request:** `{"query": Query}`

### `Query`

| Field | Type / default | Meaning |
|---|---|---|
| `mode` | `"analytics" \| "pattern" \| "hybrid"` | analytics = `filters` only · pattern = `patterns` only · hybrid = both |
| `filters` | `ConditionGroup \| null` | Nested AND / OR / NOT tree of conditions |
| `patterns` | `PatternSpec[]`, max 3 | Chart-shape conditions |
| `universe_filter` | `{mints?, pool_addresses?} \| null` | Restrict the search to given tokens/pools (e.g. wallet holdings) |
| `ranking` | `{by, params, order}` = `final_score`, desc | `by`: `final_score` · `pattern_similarity` · `analytics_match` · any metric id (with `params`) |
| `missing_data_policy` | `"exclude"` (default) \| `"include_unknown"` | What a required condition with **no data** does: exclude the pool, or keep it flagged |
| `limit` | 1–200, default 50 | Max matches returned |
| `assumptions` | `string[]` | Carried through from the compiler for display |
| `version`, `network` | `"1.0"`, `"solana"` | Fixed |

### `Condition`

| Field | Meaning |
|---|---|
| `metric` | Metric id from the catalog below |
| `op` | `gt` `gte` `lt` `lte` `between` (needs `value` < `value2`) · series operators: `crosses_above` `crosses_below` `increasing` `decreasing` |
| `value`, `value2` | Thresholds in the metric's unit (USD as plain dollars, percents as numbers: 5 = 5%) |
| `params` | Metric parameters (e.g. `window`, `tf`, `period`) plus operator parameters `within_bars` (crosses, default 3) and `bars` (increasing/decreasing, default 12) |
| `required` | `true` (default) = hard filter; `false` = soft condition that only affects the score |
| `weight` | > 0, default 1, weight of a soft condition in the score |

`ConditionGroup` is `{ "op": "AND" | "OR" | "NOT", "items": [Condition | ConditionGroup, ...] }`, and a `NOT` group has exactly one item.

### `PatternSpec`

| Field | Default | Meaning |
|---|---|---|
| `source` | — | `library` (needs `library_id`) · `drawn` (needs `points`, 8–512 numbers) · `token_window` (needs `{pool_address, start_ts, end_ts}` = "find charts like this one") |
| `series` | `price` | `price` (close) or `volume` |
| `timeframe` | `15m` | `1m` `5m` `15m` `1h` `4h` `1d` |
| `window_bars` | 64 (16–256) | Nominal figure length in bars |
| `time_flex` | 0.3 (0–0.75) | The figure may last ±30% bars: 7 end-anchored window lengths are tried |
| `algorithm` | `dtw` | `dtw` (Sakoe–Chiba band `band`, default 0.1) · `euclidean` · `pearson` |
| `min_similarity` | template default (0.8; `steady_uptrend` 0.87) | Similarity threshold. Template defaults are calibrated so that random walks pass at most ~5% of the time |
| `invert`, `weight`, `required` | `false`, 1, `true` | Upside-down figure · score weight · hard or soft |

### Metric catalog (`GET /metrics` returns it as JSON)

Metrics fall into three cost classes, and the cascade evaluates them in this order:

**Free** (taken from the universe snapshot, 0 extra API calls). Window params use `m5` `h1` `h6` `h24`.

| Metric | Unit | Params (default) | Notes |
|---|---|---|---|
| `price_usd`, `liquidity_usd`, `fdv_usd` | usd | — | `liquidity_usd` = pool reserves |
| `market_cap_usd` | usd | — | `null` for unverified tokens (≈28% of pools); **never FDV** |
| `volume_usd` | usd | `window` (h24) | |
| `price_change_pct` | pct | `window` (h24) | |
| `buys`, `sells`, `buyers`, `sellers` | count | `window` (h24) | transactions / unique wallets |
| `pool_age_hours` | hours | — | |
| `relative_volume` | ratio | `window` (h1), `baseline` (h24) | `v_window / ((v_baseline − v_window) / (H_baseline/H_window − 1))`: the current window vs the average of the rest of the baseline |
| `buy_sell_count_ratio`, `buyer_seller_ratio` | ratio | `window` (h1) | zero denominator → `null` |
| `volume_to_mcap`, `volume_to_liquidity` | ratio | `window` (h24) | |
| `percentile_rank` | pct | `metric` (volume_usd), `window` (h24) | cross-sectional rank of a free metric within the universe |

**Token info** (1 CoinGecko call per token, cached 1 h, only for candidates that survive the free stages):

| Metric | Unit |
|---|---|
| `holders_count` | count |
| `top10_holders_pct` | pct |
| `gt_score` | score (GeckoTerminal) |

**OHLCV** (1 call per pool and timeframe, shared by all series metrics and patterns). All take `tf` (15m) and support series operators.

| Metric | Unit | Extra params (default) |
|---|---|---|
| `rsi` | index | `period` (14), Wilder |
| `ema`, `sma` | usd | `period` (20) |
| `macd_hist` | usd | 12/26/9 |
| `atr_pct` | pct of price | `period` (14) |
| `bb_width` | pct | `period` (20), 2σ |
| `roc` | pct | `period` (12) |
| `price_close`, `volume_bar` | usd | — |
| `zscore_volume` | index | `lookback` (48) |
| `max_drawdown_pct` | pct, **positive depth** (25 = fell 25% below the running peak) | `lookback` (96) |
| `volatility_pct` | pct | `lookback` (96) |

Bars with no trades are missing from CoinGecko's response. `sol-core` fills them as flat bars (O=H=L=C = previous close, volume 0), so every series sits on a continuous time grid.

### Pattern library (`GET /patterns`)

Every template has a **structural validator**: DTW proposes a candidate, and rules with explicit numbers confirm the figure. For a double bottom, for example: lows within 4% of each other, neckline ≥ 5% above them, a prior decline, then a breakout. `review` is the share of windows accepted on recorded data that a human judged to be the real figure.

| `id` | Status | Human review |
|---|---|---|
| `volume_spike` (volume series) | stable | 7/8 |
| `steady_uptrend` | stable | 5/6 |
| `pump_and_dump` | stable | 4/5 |
| `breakout_after_consolidation` | stable | 5/8 before tuning |
| `v_recovery` | stable | 3/5 before tuning |
| `rounded_top` | stable | 4/7 before tuning |
| `cup_and_handle` | **beta** | 2/5 |
| `bull_flag` | **beta** | 2/8 |
| `double_bottom` | **beta** | 1/5 |
| `accumulation_range` | **beta** | 1/8 |

**v0.1.1 classic chart patterns** (list from smart-trade.news «Паттерны в трейдинге»): `double_top`, `triple_bottom`, `triple_top`, `inverse_head_and_shoulders`, `head_and_shoulders`, `bull_rectangle`, `bear_rectangle`, `bear_flag`, `bull_pennant`, `bear_pennant`, `inverted_cup_and_handle`, `symmetrical_triangle`, `rising_wedge`, `falling_wedge`. Bearish twins reuse the bullish rules on the mirrored series. Reversal figures end at the confirmed break (neckline or support); continuation and bilateral figures end inside the consolidation, before the breakout. Where the article contradicts common usage (bear pennant, rising wedge) the conventional reading is used. Their status comes from the LLM review below.

Beta templates are still searchable, but every result using one carries the warning `beta_pattern:<id>`.

---

## Output: `SearchResult`

| Field | Meaning |
|---|---|
| `query` | The query that was executed (echo) |
| `matches` | `Match[]`, ranked, at most `limit` |
| `stages` | Candidate count after each cascade stage: `universe → data_available → hard_snapshot → soft_snapshot_prerank → ohlcv_fetch → hard_series → pattern_prefilter → pattern_exact → ranked` |
| `exclusions_sample` | Up to 20 excluded pools with the stage and a human-readable reason |
| `not_evaluated_budget` | Candidates not checked because of the per-search fetch cap (40) or the daily API budget. They are reported, not silently dropped |
| `warnings` | `ranking_fallback_liquidity` · `budget_exhausted` · `beta_pattern:<id>` · `threshold_out_of_domain:<metric>` (e.g. a negative threshold on a metric that is always ≥ 0) · `universe_stale:<N>m` (the market snapshot is older than 30 min: refreshes are failing) |
| `as_of`, `universe_as_of` | When the search ran / when the market snapshot was taken |
| `data_sources` | e.g. `coingecko:megafilter`, `coingecko:ohlcv`, `coingecko:token_info` |
| `calls_used`, `core_version` | API requests made for this search · engine version |

### `Match`

| Field | Meaning |
|---|---|
| `pool_address`, `base_token_mint`, `symbol`, `name`, `dex` | Identity |
| `status` | `match`, or `match_with_unknowns` (a required condition had no data and the policy was `include_unknown`) |
| `conditions` | One `ConditionResult` per leaf condition (below) |
| `patterns` | One `PatternResult` per pattern (below) |
| `analytics_match` | Σ weights of passed soft conditions / Σ weights of soft conditions with data (`unknown` neither helps nor hurts) |
| `pattern_similarity` | Weighted mean similarity of the patterns |
| `final_score` | Weighted mix of the two above (only the parts that exist). It is a **match score, not a probability of price going up** |
| `rank_value` | The value the list is sorted by |
| `data_coverage` | Share of conditions and patterns that could actually be evaluated |
| `key_metrics` | `price_usd`, `market_cap_usd`, `fdv_usd`, `liquidity_usd`, `volume_usd_h24`, `buys_h24`, `sells_h24` |

`ConditionResult`: `path` (e.g. `filters.items[2]`), `metric`, `params`, `op`, `value`, `value2`, **`actual`** (the computed value, or `null`), **`status`** (`pass` · `fail` · `unknown`), `required`, `weight`, `unit`, `source`, `as_of`, `note` (e.g. `zero_denominator`, `insufficient_history`, why a metric is unavailable).

`PatternResult`: `similarity`, `status`, `algorithm`, `timeframe`, z-normalized `query_series` and `matched_series` (for drawing the overlay), `matched_start_ts`/`matched_end_ts`, `structure` (each check: `name`, `value`, `threshold`, `ok`), `structure_ok`, `note` (`no_ohlcv`, `insufficient_history`, `pruned: …`, `structure failed: …`).

Logic is three-valued. AND: any `fail` → fail, else any `unknown` → unknown. OR: any `pass` → pass, else any `unknown` → unknown. NOT swaps pass and fail. Missing data is never treated as 0.

### Real example (recorded CoinGecko snapshot, 100 Solana pools)

Query: liquidity ≥ $50K, market cap ≤ $20M, 1h volume ≥ 1.2× the previous hourly average; buys/sells ≥ 1.1 is a soft condition; `include_unknown`.

```jsonc
// stages: universe 100 → data_available 100 → hard_snapshot 12 → … → ranked 5
{
  "symbol": "UBF", "dex": "pumpswap", "status": "match_with_unknowns",
  "analytics_match": 1.0, "final_score": 1.0, "data_coverage": 0.75,
  "key_metrics": {"liquidity_usd": 3479701.19, "market_cap_usd": null, "fdv_usd": 2869279875.24, "...": "..."},
  "conditions": [
    {"path": "filters.items[2]", "metric": "relative_volume", "params": {"window": "h1", "baseline": "h24"},
     "op": "gte", "value": 1.2, "actual": 1.952, "status": "pass", "required": true,
     "unit": "ratio", "source": "computed", "as_of": "2026-12-09T01:41:32Z"},
    {"path": "filters.items[3]", "metric": "buy_sell_count_ratio", "op": "gte", "value": 1.1,
     "actual": 6.526, "status": "pass", "required": false, "unit": "ratio", "source": "computed"}
  ]
}
// exclusions_sample:
//   LIANG    hard_snapshot  "liquidity_usd = $40.2K fails ≥ $50.0K"
//   CLAUDIA  hard_snapshot  "relative_volume = 0.29× fails ≥ 1.20×"
```

The same match, rendered by `sol_core.engine.explain.explain_match` (deterministic, no LLM):

```
liquidity_usd = $3.48M ≥ $50.0K ✓
market_cap_usd = n/a (unknown)              ← FDV $2.87B exists, but is not used as market cap
relative_volume = 1.95× ≥ 1.20× ✓
buy_sell_count_ratio = 6.53× ≥ 1.10× ✓ (soft)
```

More full examples generated by the engine from recorded data are in [`fixtures/samples/`](fixtures/samples/).

---

## Other endpoints

| Endpoint | Returns |
|---|---|
| `GET /metrics` | The catalog: `id, label, unit, cost, source, params[{name,type,default,choices,min,max}], description, available, supports_series, min_value` |
| `GET /patterns` | Templates: `id, name, description, points[64], default_series, default_timeframe, tags, status, review` |
| `GET /pools/{address}?tf=15m` | `{snapshot, ohlcv}`. The pool's snapshot, plus a gap-filled OHLCV series if `tf` is given |
| `GET /health` | `{status: ok \| degraded, universe_as_of, universe_age_s, universe_size, budget{calls_today, daily_budget, reserve_fraction, rpm_limit, exhausted_background, exhausted_all}}` |

| Error | When |
|---|---|
| 422 | Request does not match the schema (e.g. `mode: analytics` without filters) |
| 422 `{"error": "invalid_query", "errors": [...]}` | `/search/execute`: unknown or unavailable metric, invalid params (window, timeframe…), series operator on a snapshot metric, unknown library pattern, invalid ranking. Earlier versions answered 200 with zero matches (or 500 for an unknown pattern) |
| 503 `llm_unavailable` | Compiler not configured or LLM unreachable |
| 503 `universe_not_ready` | No market snapshot loaded yet |
| 404 `pool_not_found` · 429 `budget_exhausted` | `/pools/{address}` |

---

## Using it

### As a router in your FastAPI app

```python
from fastapi import FastAPI
from sol_core.api.deps import build_core_deps
from sol_core.api.router import build_core_router
from sol_core.compiler.llm import llm_from_env
from sol_core.config import load_dotenv
from sol_core.data.coingecko import provider_from_env

load_dotenv()                                   # COINGECKO_API_KEY, LLM_* from .env
provider = provider_from_env()                  # live CoinGecko Pro + cache + budget
provider.refresh_universe()                     # call every UNIVERSE_REFRESH_SEC from your scheduler
app = FastAPI()
app.include_router(build_core_router(build_core_deps(provider, llm_from_env())), prefix="/api/v1")
```

### As a library (offline, on recorded data)

```python
from sol_core.api.deps import build_core_deps
from sol_core.data.fixtures import FixtureProvider
from sol_core.dsl.models import Query
from sol_core.engine.explain import explain_match

deps = build_core_deps(FixtureProvider("fixtures"), llm=None)
result = deps.executor.execute(Query.model_validate({
    "mode": "analytics",
    "filters": {"op": "AND", "items": [{"metric": "liquidity_usd", "op": "gte", "value": 50000},
                                       {"metric": "top10_holders_pct", "op": "lt", "value": 50}]},
}))
for m in result.matches:
    print(m.symbol, explain_match(m))
```

### Configuration (`.env`)

| Variable | Default | |
|---|---|---|
| `COINGECKO_API_KEY` | — | Sent only as the `x-cg-pro-api-key` header, never logged |
| `COINGECKO_BASE_URL` | `https://pro-api.coingecko.com/api/v3` | |
| `UNIVERSE_SIZE` / `UNIVERSE_REFRESH_SEC` | 300 / 600 | 15 megafilter pages per refresh (20 pools per page) |
| `DAILY_CREDIT_BUDGET` / `RPM_LIMIT` | 9000 / 450 | Background work stops at 80% of the budget; the last 20% is reserved for interactive searches |
| `CACHE_PATH` | `./scope_cache.sqlite` | Survives restarts (including the daily credit counter) |
| `LLM_BASE_URL` / `LLM_MODEL` / `LLM_API_KEY` | OpenRouter / — / — | Any OpenAI-compatible provider that supports JSON-schema output |

---

## How CoinGecko API is used

| Endpoint | Used for | Cost |
|---|---|---|
| `GET /onchain/pools/megafilter?networks=solana&sort=h24_volume_usd_desc&reserve_in_usd_min=10000` | The searchable universe and every free metric | 15 calls per refresh (~2,160 per day at 10-minute refresh) |
| `GET /onchain/networks/solana/pools/{pool}/ohlcv/{minute\|hour\|day}` | Indicators, series operators, pattern search, charts | 1 per pool and timeframe, cached for one bar, max 40 pools per search |
| `GET /onchain/networks/solana/tokens/{mint}/info` | Holders count, top-10 share, GT score | 1 per token, cached 1 h, candidates only |

Market data by [CoinGecko](https://www.coingecko.com/en/api).

---

## Validation (full log: [`docs/spikes/results.md`](docs/spikes/results.md))

- **Compiler (H5):** 39/40 = **98%** exact match on 40 reference queries (15 analytics, 10 pattern, 10 hybrid, 5 with unsupported concepts; 5 in Russian).
- **Shape search (H6):** on synthetic data (planted figures with noise and ±20% time warp, 1,200 random walks), recall ≥ 0.83 and false positives on noise ≤ 3.3% for every template. On real recorded data, a human review of every accepted window found 34/65 real figures, which split the library into stable and beta templates as listed above. The post-tuning precision is in-sample only; an out-of-sample re-check on fresh data is still pending.
- 342 offline tests (`pytest`) that run on recorded CoinGecko fixtures, with no network access.

## What sol-core does not do

- It does not predict prices. Scores measure how well a token matches your query.
- It does not let the LLM compute, see data or write explanations. Explanations are templated from computed values.
- It does not invent missing data: `null` stays `unknown`, market cap is never filled from FDV, and unevaluated candidates are counted.
- No on-chain indexing of its own: all market data comes from CoinGecko.

## Development

```bash
git clone https://github.com/NIkOS-0/sol-core && cd sol-core
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest -q                                          # offline
python -m sol_core.compiler.eval                   # H5, needs LLM_* in .env
python -m sol_core.patterns.eval_synthetic --pooled   # H6 synthetic acceptance run
python scripts/make_pattern_review.py              # review page of accepted figures → tools/pattern_review.html
```

MIT, see [LICENSE](LICENSE).

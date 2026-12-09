# sol-core

**Behavioral search engine core for Solana markets.** Describe what a token should be *doing* — in plain language or a small JSON DSL — and `sol-core` checks every condition with real math on CoinGecko on-chain data, ranks the matches and explains each number.

> Status: **v0.1.0** — built during the CoinGecko × Superteam **Long Tail** hackathon (Dec 1–15, 2026).
> Validated on recorded CoinGecko data: NL→DSL compiler 98% exact match on 40 queries (H5). Shape search is reliable for simple shapes (trends, V-recoveries); multi-leg chart figures need structural validation, which is work in progress (H6). Details: [`docs/spikes/results.md`](docs/spikes/results.md).

`sol-core` is the open-source (MIT) engine shared by two separate products:

| Product | What it is | Track |
|---|---|---|
| [**SolanaScope**](https://github.com/NIkOS-0/SolanaScope) | Web research tool: behavioral search, verifiable share cards attested on Solana, "what happened next" stats, daily Behavior Report | Analytics, Data & Media |
| [**SolanaSerf**](https://github.com/NIkOS-0/SolanaSerf) | Native Android app for Solana Seeker: always-on search agents with push alerts, Mobile Wallet Adapter sign-in, finger-drawn patterns | Seeker Mobile Apps |

## Principles

- **The LLM compiles intent; math decides.** The language model only turns text into a validated query. It never sees market data, never invents values and never writes the explanations.
- **Missing data is `unknown`, never `0`.** Every condition is `pass`, `fail` or `unknown`, with the actual value, unit, source and timestamp.
- **Market cap is not FDV.** No silent substitutions.
- **Hard filters are hard.** A high pattern similarity never compensates for a violated required condition.
- **Cheap first, expensive later.** A staged cascade evaluates free snapshot metrics before spending API credits on OHLCV and pattern matching, and reports every stage.

## What's inside

```
sol_core/
  dsl/        Query DSL (pydantic) + JSON Schema
  data/       CoinGecko provider (megafilter universe, pool OHLCV), SQLite cache, credit/RPM budget governor, offline fixtures
  metrics/    Metric registry and catalog (snapshot, derived, indicator metrics)
  math/       Stats, technical indicators, z-normalized DTW / Euclidean / Pearson similarity, LB_Keogh
  patterns/   Built-in pattern library (double bottom, cup & handle, bull flag, accumulation, ...)
  engine/     Tri-state condition evaluation, search cascade, scoring, deterministic explanations
  compiler/   Natural language → DSL compiler (OpenAI-compatible LLM) + evaluation set
  api/        FastAPI router shared by both products
```

## Query example

"Solana tokens with liquidity over $50k, market cap under $2M, 1h volume at least 3× the previous 24h hourly average and twice as many buys as sells in the last hour":

```json
{
  "mode": "analytics",
  "filters": {"op": "AND", "items": [
    {"metric": "liquidity_usd", "op": "gte", "value": 50000},
    {"metric": "market_cap_usd", "op": "lte", "value": 2000000},
    {"metric": "relative_volume", "op": "gte", "value": 3, "params": {"window": "h1", "baseline": "h24"}},
    {"metric": "buy_sell_count_ratio", "op": "gte", "value": 2, "params": {"window": "h1"}}
  ]},
  "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"},
  "limit": 50
}
```

`relative_volume(h1, h24) = volume_h1 / ((volume_h24 − volume_h1) / 23)`: the current hour against the average of the previous 23 hours.

## Pattern similarity

Both series are z-normalized; DTW uses a Sakoe–Chiba band and squared cost. Similarity is `clip(1 − d / (2·√n), 0, 1)`: 1 for an identical shape, 0 for the inverted one. LB_Keogh prunes candidates only when the bound already proves they're below the threshold, so pruning never loses a match.

## Install (development)

```bash
git clone https://github.com/NIkOS-0/sol-core && cd sol-core
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env    # fill in COINGECKO_API_KEY and LLM_* locally, never commit
pytest -q               # offline: tests use recorded fixtures
```

## How CoinGecko API is used

- `GET /onchain/pools/megafilter` (Solana) builds the searchable universe: price, market cap, FDV, reserves, volumes and price changes for m5/h1/h6/h24, buys/sells/buyers/sellers, pool age.
- `GET /onchain/networks/solana/pools/{address}/ohlcv/{timeframe}` feeds indicators (RSI, MACD, ATR, Bollinger, ...) and pattern matching. It's fetched lazily, only for candidates that survive the cheap stages.
- A budget governor keeps usage under the plan's RPM and daily credit limits, with a reserve for interactive use.

Market data by [CoinGecko](https://www.coingecko.com/en/api).

## License

MIT, see [LICENSE](LICENSE).

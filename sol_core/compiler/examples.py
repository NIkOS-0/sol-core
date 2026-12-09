"""Few-shot examples for the query compiler (validated by tests)."""

EXAMPLES: list[dict] = [
    {
        "kind": "spec_example",
        "text": "Solana tokens with liquidity over $50k, market cap under $2M, 1h volume at least 3x the previous 24h hourly average and twice as many buys as sells in the last hour",
        "output": {"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
            {"metric": "liquidity_usd", "op": "gt", "value": 50000},
            {"metric": "market_cap_usd", "op": "lt", "value": 2000000},
            {"metric": "relative_volume", "op": "gte", "value": 3, "params": {"window": "h1", "baseline": "h24"}},
            {"metric": "buy_sell_count_ratio", "op": "gte", "value": 2, "params": {"window": "h1"}}]},
            "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"}},
            "assumptions": [], "unresolved": []},
    },
    {
        "kind": "rsi",
        "text": "RSI below 30 on the 1h chart, liquidity at least 100k",
        "output": {"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
            {"metric": "rsi", "op": "lt", "value": 30, "params": {"tf": "1h", "period": 14}},
            {"metric": "liquidity_usd", "op": "gte", "value": 100000}]},
            "ranking": {"by": "rsi", "params": {"tf": "1h"}, "order": "asc"}},
            "assumptions": ["RSI period 14 (standard)"], "unresolved": []},
    },
    {
        "kind": "pattern",
        "text": "find coins that look like a double bottom on 15m",
        "output": {"query": {"mode": "pattern", "patterns": [
            {"source": "library", "library_id": "double_bottom", "timeframe": "15m", "min_similarity": 0.8}],
            "ranking": {"by": "pattern_similarity", "order": "desc"}},
            "assumptions": ["double_bottom is a beta pattern (human review precision 1/5) — treat matches as candidates"],
            "unresolved": []},
    },
    {
        "kind": "hybrid",
        "text": "accumulation range on 15m, liquidity above 100k, ideally more buyers than sellers in the last hour",
        "output": {"query": {"mode": "hybrid", "filters": {"op": "AND", "items": [
            {"metric": "liquidity_usd", "op": "gt", "value": 100000},
            {"metric": "buyer_seller_ratio", "op": "gt", "value": 1, "params": {"window": "h1"}, "required": False}]},
            "patterns": [{"source": "library", "library_id": "accumulation_range", "timeframe": "15m", "min_similarity": 0.8}],
            "ranking": {"by": "final_score", "order": "desc"}},
            "assumptions": ["'ideally' treated as a soft preference"], "unresolved": []},
    },
    {
        "kind": "big_volume",
        "text": "tokens with big volume but price barely moved in the last hour",
        "output": {"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
            {"metric": "relative_volume", "op": "gte", "value": 3, "params": {"window": "h1", "baseline": "h24"}},
            {"metric": "price_change_pct", "op": "between", "value": -5, "value2": 5, "params": {"window": "h1"}}]},
            "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"}},
            "assumptions": ["'big volume' read as 1h volume ≥ 3× the previous hourly average",
                            "'price barely moved' read as 1h price change between -5% and +5%"], "unresolved": []},
    },
    {
        "kind": "unresolved",
        "text": "tokens with good social sentiment and liquidity above 50k",
        "output": {"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
            {"metric": "liquidity_usd", "op": "gt", "value": 50000}]}},
            "assumptions": [], "unresolved": ["social sentiment"]},
    },
    {
        "kind": "holders",
        "text": "tokens where the top 10 holders own less than 30% and there are more than 5000 holders",
        "output": {"query": {"mode": "analytics", "filters": {"op": "AND", "items": [
            {"metric": "top10_holders_pct", "op": "lt", "value": 30},
            {"metric": "holders_count", "op": "gt", "value": 5000}]},
            "ranking": {"by": "holders_count", "order": "desc"}},
            "assumptions": [], "unresolved": []},
    },
]

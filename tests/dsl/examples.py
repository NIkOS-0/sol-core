SPEC_EXAMPLE_QUERY = {
    "mode": "analytics",
    "filters": {
        "op": "AND",
        "items": [
            {"metric": "liquidity_usd", "op": "gte", "value": 50000},
            {"metric": "market_cap_usd", "op": "lte", "value": 2000000},
            {"metric": "relative_volume", "op": "gte", "value": 3, "params": {"window": "h1", "baseline": "h24"}},
            {"metric": "buy_sell_count_ratio", "op": "gte", "value": 2, "params": {"window": "h1"}},
        ],
    },
    "ranking": {"by": "relative_volume", "params": {"window": "h1", "baseline": "h24"}, "order": "desc"},
    "limit": 50,
}

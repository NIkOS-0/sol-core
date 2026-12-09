"""Live smoke test of the data layer. Usage: $env:COINGECKO_API_KEY="..."; python scripts/smoke_live.py
Credits: UNIVERSE_SIZE/20 megafilter pages + 3 OHLCV + 1 token info."""

import time
from pathlib import Path

from sol_core.config import load_dotenv
from sol_core.data.coingecko import provider_from_env

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
p = provider_from_env()
t0 = time.perf_counter()
u = p.refresh_universe()
print(f"universe: {len(u.pools)} pools in {time.perf_counter() - t0:.1f}s, error={p.last_refresh_error}")
for snap in u.pools[:3]:
    o = p.get_ohlcv(snap.pool_address, "15m")
    print(f"{snap.symbol:>10} liq=${snap.liquidity_usd:,.0f} bars={len(o) if o else None}")
info = p.get_token_info(u.pools[0].base_token_mint)
print(f"token info {u.pools[0].symbol}: holders={info and info.holders_count} top10={info and info.top10_holders_pct} gt={info and info.gt_score}")
print("budget:", p.budget_status())

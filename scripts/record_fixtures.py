"""Record CoinGecko responses into fixtures/ for offline development.

Usage:
  set COINGECKO_API_KEY=...   (PowerShell: $env:COINGECKO_API_KEY="...")
  python scripts/record_fixtures.py --pages 5 --ohlcv-pools 60 --timeframes 15m,1h --out fixtures/
Credits used: pages + ohlcv_pools * len(timeframes).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _cg import CG  # noqa: E402

from sol_core.data.parsers import parse_megafilter_page, timeframe_to_cg  # noqa: E402
from sol_core.data.scrub import scrub  # noqa: E402


def record_token_info(cg: CG, pools: list, n: int, out: Path) -> None:
    if n <= 0:
        return
    (out / "token_info").mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    for p in sorted(pools, key=lambda p: p.liquidity_usd or 0, reverse=True):
        if len(seen) >= n or not p.base_token_mint or p.base_token_mint in seen:
            continue
        seen.add(p.base_token_mint)
        status, body, _ = cg.get(f"/onchain/networks/solana/tokens/{p.base_token_mint}/info")
        if status == 200 and body:
            (out / "token_info" / f"{p.base_token_mint}.json").write_text(json.dumps(scrub(body, [cg.key])))
        print(f"token_info {p.symbol}: {status}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=5)
    ap.add_argument("--ohlcv-pools", type=int, default=60)
    ap.add_argument("--timeframes", default="15m,1h")
    ap.add_argument("--ohlcv-limit", type=int, default=1000)
    ap.add_argument("--megafilter-params", default="", help="extra query string from spike H1, e.g. 'sort=h24_volume_usd_desc'")
    ap.add_argument("--token-info", type=int, default=0, help="also record /tokens/{mint}/info for the top N pools by liquidity")
    ap.add_argument("--only-token-info", action="store_true", help="skip megafilter/OHLCV; read pools from existing universe pages")
    ap.add_argument("--out", default="fixtures/")
    a = ap.parse_args()

    cg = CG()
    out = Path(a.out)
    (out / "universe").mkdir(parents=True, exist_ok=True)
    (out / "ohlcv").mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    extra = dict(parse_qsl(a.megafilter_params))
    pools = []
    if a.only_token_info:
        for f in sorted((out / "universe").glob("page_*.json")):
            pools.extend(parse_megafilter_page(json.loads(f.read_text()), now))
        record_token_info(cg, pools, a.token_info, out)
        print(f"done, credits used: {cg.calls}")
        return
    for page in range(1, a.pages + 1):
        status, body, _ = cg.get("/onchain/pools/megafilter", {"networks": "solana", "page": page, **extra})
        if status != 200 or not body or not body.get("data"):
            print(f"page {page}: status {status}, stopping")
            break
        (out / "universe" / f"page_{page}.json").write_text(json.dumps(scrub(body, [cg.key]), indent=1))
        pools.extend(parse_megafilter_page(body, now))
        print(f"page {page}: {len(body['data'])} pools")

    pools.sort(key=lambda p: p.liquidity_usd or 0, reverse=True)
    # spread over liquidity tiers: top, middle, tail
    n = min(a.ohlcv_pools, len(pools))
    idx = sorted({round(i * (len(pools) - 1) / max(n - 1, 1)) for i in range(n)}) if pools else []
    for i in idx:
        p = pools[i]
        for tf in a.timeframes.split(","):
            name, agg = timeframe_to_cg(tf)  # type: ignore[arg-type]
            status, body, _ = cg.get(f"/onchain/networks/solana/pools/{p.pool_address}/ohlcv/{name}",
                                     {"aggregate": agg, "limit": a.ohlcv_limit})
            if status == 200 and body:
                (out / "ohlcv" / f"{p.pool_address}_{tf}.json").write_text(json.dumps(scrub(body, [cg.key])))
            print(f"ohlcv {p.symbol} {tf}: {status}")
    record_token_info(cg, pools, a.token_info, out)
    (out / "meta.json").write_text(json.dumps({"recorded_at": now.isoformat(), "calls": cg.calls}))
    print(f"done, credits used: {cg.calls}")


if __name__ == "__main__":
    main()

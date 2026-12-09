"""Spikes H1-H3 against the live CoinGecko API; results are appended to docs/spikes/results.md.

Usage: python scripts/spikes.py h1 [--params "sort=h24_volume_usd_desc&reserve_in_usd_min=10000"]
       python scripts/spikes.py h2
       python scripts/spikes.py h3
H4 (WebSocket) is a manual check: see docs/spikes/results.md.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from _cg import CG  # noqa: E402

from sol_core.data.parsers import parse_megafilter_page, timeframe_to_cg  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "docs" / "spikes" / "results.md"
CACHE = Path(__file__).resolve().parents[1] / "fixtures" / "_raw"


def report(title: str, lines: list[str]) -> None:
    text = f"\n## {title} — {datetime.now(UTC):%Y-%m-%d %H:%M UTC}\n\n" + "\n".join(f"- {x}" for x in lines) + "\n"
    print(text)
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(text)


def h1(cg: CG, params: str) -> None:
    extra = dict(parse_qsl(params))
    sizes, latencies, all_pools, attr_keys, tx_keys = [], [], [], Counter(), Counter()
    for page in range(1, 4):
        status, body, dt = cg.get("/onchain/pools/megafilter", {"networks": "solana", "page": page, **extra})
        latencies.append(dt)
        if status != 200 or not body:
            report("H1 megafilter", [f"page {page}: HTTP {status}: {json.dumps(body)[:300]}"])
            return
        data = body.get("data") or []
        sizes.append(len(data))
        for item in data:
            attr_keys.update((item.get("attributes") or {}).keys())
            for w, v in ((item.get("attributes") or {}).get("transactions") or {}).items():
                tx_keys.update(f"{w}.{k}" for k in (v or {}))
        all_pools += parse_megafilter_page(body, datetime.now(UTC))
        if not data:
            break
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / "h1_pools.json").write_text(json.dumps([p.pool_address for p in sorted(all_pools, key=lambda p: p.liquidity_usd or 0, reverse=True)]))
    n = len(all_pools) or 1
    report("H1 megafilter", [
        f"params: networks=solana {params or '(none)'}",
        f"page sizes: {sizes}; median latency {statistics.median(latencies):.2f}s",
        f"attribute keys: {sorted(attr_keys)}",
        f"transaction keys: {sorted(tx_keys)}",
        f"market_cap_usd null share: {sum(p.market_cap_usd is None for p in all_pools) / n:.0%}",
        f"liquidity null share: {sum(p.liquidity_usd is None for p in all_pools) / n:.0%}",
        f"buyers h1 present share: {sum(p.buyers['h1'] is not None for p in all_pools) / n:.0%}",
        f"extra keys parsed: {sorted({k for p in all_pools for k in p.extra})}",
        f"credits used so far: {cg.calls}",
        "DECISION: UNIVERSE_PAGES = ceil(UNIVERSE_SIZE / page size); megafilter params for C2 = <fill in>",
    ])


def h2(cg: CG) -> None:
    pools = json.loads((CACHE / "h1_pools.json").read_text())
    picks = pools[:3] + pools[len(pools) // 2 - 2: len(pools) // 2 + 2] + pools[-3:]
    lines = []
    for tf in ("5m", "15m", "1h"):
        name, agg = timeframe_to_cg(tf)
        for addr in picks:
            status, body, dt = cg.get(f"/onchain/networks/solana/pools/{addr}/ohlcv/{name}", {"aggregate": agg, "limit": 1000})
            rows = ((body or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list") or []
            ts = sorted(r[0] for r in rows)
            step = {"5m": 300, "15m": 900, "1h": 3600}[tf]
            gaps = sum(1 for a, b in zip(ts, ts[1:], strict=False) if b - a != step)
            zero_vol = sum(1 for r in rows if not r[5])
            lines.append(f"{tf} {addr[:8]}…: HTTP {status}, bars {len(rows)}, gaps {gaps}, zero-volume bars {zero_vol}, {dt:.2f}s")
    addr = picks[0]
    status, body, _ = cg.get(f"/onchain/networks/solana/pools/{addr}/ohlcv/hour", {"aggregate": 1, "limit": 10, "before_timestamp": int(datetime.now(UTC).timestamp()) - 86400 * 3})
    rows = ((body or {}).get("data") or {}).get("attributes", {}).get("ohlcv_list") or []
    lines.append(f"before_timestamp (3 days ago): HTTP {status}, newest bar ts {max((r[0] for r in rows), default=None)}")
    lines.append(f"credits used: {cg.calls}")
    report("H2 OHLCV", lines)


def h3(cg: CG) -> None:
    pools = json.loads((CACHE / "h1_pools.json").read_text())
    status, body, _ = cg.get(f"/onchain/networks/solana/pools/multi/{','.join(pools[:3])}", {"include": "base_token"})
    mints = [(i.get("relationships", {}).get("base_token", {}).get("data", {}).get("id", "")).removeprefix("solana_") for i in (body or {}).get("data", [])]
    lines = [f"pools/multi: HTTP {status}"]
    for mint in [m for m in mints if m][:3]:
        for path in (f"/onchain/networks/solana/tokens/{mint}/info", f"/onchain/networks/solana/tokens/{mint}/top_holders",
                     f"/onchain/networks/solana/tokens/{mint}/holders_chart"):
            st, b, _ = cg.get(path)
            keys = sorted(((b or {}).get("data") or {}).get("attributes", {}).keys()) if isinstance((b or {}).get("data"), dict) else type((b or {}).get("data")).__name__
            lines.append(f"{path.split(mint)[1]} {mint[:6]}…: HTTP {st}; attribute keys {keys}")
    lines.append(f"credits used: {cg.calls}")
    lines.append("DECISION: available_extras for default_registry = <fill in: holders_count / top10_holders_pct / gt_score>")
    report("H3 holders", lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spike", choices=["h1", "h2", "h3"])
    ap.add_argument("--params", default="")
    a = ap.parse_args()
    cg = CG()
    {"h1": lambda: h1(cg, a.params), "h2": lambda: h2(cg), "h3": lambda: h3(cg)}[a.spike]()


if __name__ == "__main__":
    main()

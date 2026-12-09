# Spike results (H1–H8)

Hypotheses are defined in `docs/superpowers/specs/2026-12-09-solanascope-design.md` §5.
`scripts/spikes.py` appends its sections below automatically.

## H4 — CoinGecko WebSocket (manual)

- [ ] Which channels exist for on-chain pools (OHLCV / trades / pool updates)?
- [ ] How are credits counted for WebSocket messages on the Analyst plan?
- [ ] Record 10 minutes for 3 pools to `fixtures/_raw/ws_sample.jsonl` (not committed).
- Decision (default: SolanaSerf polls the snapshot, no WebSocket): _TBD_

## H1 megafilter — 2026-12-09 01:40 UTC

- params: networks=solana (none)
- page sizes: [20, 20, 20]; median latency 0.28s
- attribute keys: ['address', 'base_token_price_native_currency', 'base_token_price_quote_token', 'base_token_price_usd', 'fdv_usd', 'market_cap_usd', 'name', 'pool_created_at', 'price_change_percentage', 'quote_token_price_base_token', 'quote_token_price_native_currency', 'quote_token_price_usd', 'reserve_in_usd', 'transactions', 'volume_usd']
- transaction keys: ['h1.buyers', 'h1.buys', 'h1.sellers', 'h1.sells', 'h1.unique_traders', 'h24.buyers', 'h24.buys', 'h24.sellers', 'h24.sells', 'h24.unique_traders', 'h6.buyers', 'h6.buys', 'h6.sellers', 'h6.sells', 'h6.unique_traders', 'm15.buyers', 'm15.buys', 'm15.sellers', 'm15.sells', 'm15.unique_traders', 'm30.buyers', 'm30.buys', 'm30.sellers', 'm30.sells', 'm30.unique_traders', 'm5.buyers', 'm5.buys', 'm5.sellers', 'm5.sells', 'm5.unique_traders']
- market_cap_usd null share: 28%
- liquidity null share: 0%
- buyers h1 present share: 100%
- extra keys parsed: []
- credits used so far: 3
- DECISION: UNIVERSE_PAGES = ceil(UNIVERSE_SIZE / page size); megafilter params for C2 = <fill in>

## H2 OHLCV — 2026-12-09 01:41 UTC

- 5m Q4bbgbn7…: HTTP 200, bars 322, gaps 24, zero-volume bars 0, 0.34s
- 5m HktfL7iw…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.89s
- 5m EP2ib6dY…: HTTP 200, bars 1000, gaps 133, zero-volume bars 0, 0.35s
- 5m 58iQRQbA…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.41s
- 5m Fsh341BW…: HTTP 200, bars 1000, gaps 781, zero-volume bars 0, 0.30s
- 5m CaysL4cj…: HTTP 200, bars 473, gaps 273, zero-volume bars 0, 0.26s
- 5m B4Wmjc6P…: HTTP 200, bars 1000, gaps 15, zero-volume bars 0, 0.33s
- 5m 3brXPWpp…: HTTP 200, bars 69, gaps 0, zero-volume bars 0, 0.24s
- 5m ENYEHSyd…: HTTP 200, bars 1000, gaps 168, zero-volume bars 0, 0.55s
- 5m DFPjJ4pK…: HTTP 200, bars 98, gaps 0, zero-volume bars 0, 0.23s
- 15m Q4bbgbn7…: HTTP 200, bars 121, gaps 8, zero-volume bars 0, 0.27s
- 15m HktfL7iw…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.33s
- 15m EP2ib6dY…: HTTP 200, bars 1000, gaps 36, zero-volume bars 0, 0.38s
- 15m 58iQRQbA…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.30s
- 15m Fsh341BW…: HTTP 200, bars 1000, gaps 132, zero-volume bars 0, 0.46s
- 15m CaysL4cj…: HTTP 200, bars 508, gaps 297, zero-volume bars 0, 0.35s
- 15m B4Wmjc6P…: HTTP 200, bars 1000, gaps 1, zero-volume bars 0, 0.31s
- 15m 3brXPWpp…: HTTP 200, bars 23, gaps 0, zero-volume bars 0, 0.29s
- 15m ENYEHSyd…: HTTP 200, bars 1000, gaps 34, zero-volume bars 0, 0.37s
- 15m DFPjJ4pK…: HTTP 200, bars 34, gaps 0, zero-volume bars 0, 0.23s
- 1h Q4bbgbn7…: HTTP 200, bars 35, gaps 0, zero-volume bars 0, 0.26s
- 1h HktfL7iw…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.66s
- 1h EP2ib6dY…: HTTP 200, bars 1000, gaps 4, zero-volume bars 0, 0.30s
- 1h 58iQRQbA…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.33s
- 1h Fsh341BW…: HTTP 200, bars 1000, gaps 16, zero-volume bars 0, 0.58s
- 1h CaysL4cj…: HTTP 200, bars 765, gaps 296, zero-volume bars 0, 0.33s
- 1h B4Wmjc6P…: HTTP 200, bars 1000, gaps 0, zero-volume bars 0, 0.60s
- 1h 3brXPWpp…: HTTP 200, bars 6, gaps 0, zero-volume bars 0, 0.25s
- 1h ENYEHSyd…: HTTP 200, bars 1000, gaps 1, zero-volume bars 0, 0.55s
- 1h DFPjJ4pK…: HTTP 200, bars 9, gaps 0, zero-volume bars 0, 0.50s
- before_timestamp (3 days ago): HTTP 200, newest bar ts None
- credits used: 31

## H3 holders — 2026-12-09 01:41 UTC

- pools/multi: HTTP 200
- /info vekxMm…: HTTP 200; attribute keys ['address', 'banner_image_url', 'categories', 'coingecko_coin_id', 'decimals', 'description', 'developer_address', 'developer_holding_percentage', 'discord_url', 'farcaster_url', 'freeze_authority', 'gt_category_ids', 'gt_score', 'gt_score_details', 'gt_verified', 'holders', 'image', 'image_url', 'is_honeypot', 'is_nsfw', 'launchpad_details', 'mint_authority', 'name', 'symbol', 'telegram_handle', 'twitter_handle', 'websites', 'zora_url']
- /top_holders vekxMm…: HTTP 200; attribute keys ['holders', 'last_updated_at']
- /holders_chart vekxMm…: HTTP 200; attribute keys ['token_holders_list']
- /info 7vfCXT…: HTTP 200; attribute keys ['address', 'banner_image_url', 'categories', 'coingecko_coin_id', 'decimals', 'description', 'developer_address', 'developer_holding_percentage', 'discord_url', 'farcaster_url', 'freeze_authority', 'gt_category_ids', 'gt_score', 'gt_score_details', 'gt_verified', 'holders', 'image', 'image_url', 'is_honeypot', 'is_nsfw', 'mint_authority', 'name', 'symbol', 'telegram_handle', 'twitter_handle', 'websites', 'zora_url']
- /top_holders 7vfCXT…: HTTP 200; attribute keys ['holders', 'last_updated_at']
- /holders_chart 7vfCXT…: HTTP 200; attribute keys ['token_holders_list']
- /info EKpQGS…: HTTP 200; attribute keys ['address', 'banner_image_url', 'categories', 'coingecko_coin_id', 'decimals', 'description', 'developer_address', 'developer_holding_percentage', 'discord_url', 'farcaster_url', 'freeze_authority', 'gt_category_ids', 'gt_score', 'gt_score_details', 'gt_verified', 'holders', 'image', 'image_url', 'is_honeypot', 'is_nsfw', 'mint_authority', 'name', 'symbol', 'telegram_handle', 'twitter_handle', 'websites', 'zora_url']
- /top_holders EKpQGS…: HTTP 200; attribute keys ['holders', 'last_updated_at']
- /holders_chart EKpQGS…: HTTP 200; attribute keys ['token_holders_list']
- credits used: 10
- DECISION: available_extras for default_registry = <fill in: holders_count / top10_holders_pct / gt_score>

---

## Decisions after H1–H3 (2026-12-09, recorded by the core lane)

**H1 — megafilter: CONFIRMED with constraints.**
- Page size is fixed at **20 pools** (no per-page parameter). Default sort is `h6_trending`; the trending universe includes pools with ~$0 liquidity.
- `buys/sells/buyers/sellers` exist for m5/m15/m30/h1/h6/h24 (100%). `market_cap_usd` is null for 28% of pools (unverified tokens) → stays `unknown`, never FDV.
- Megafilter attributes carry no holder/GT-score fields (`extra` is empty); relationships (base/quote token, dex) are present without `include`.
- **Decision:** universe params `networks=solana&sort=h24_volume_usd_desc&reserve_in_usd_min=10000`; `UNIVERSE_SIZE=300` (15 pages) refreshed every **600 s** → ~2,160 credits/day per product, leaving ~6,800/day for OHLCV, token info and interactive search under `DAILY_CREDIT_BUDGET=9000`.
- Megafilter also supports server-side `holder_count_min/max`, `top_10_holders_percentage_min/max`, `pool_created_hour_min/max`, `buys_min/max`+duration — candidates for push-down later (P1, not MVP).

**H2 — OHLCV: CONFIRMED.**
- Up to 1000 bars per call for 5m/15m/1h; ~0.3 s per call.
- Bars without trades are **absent** (gaps), not zero-volume. Young pools return few bars (6–100).
- **Decision:** providers return OHLCV **regularized** to a continuous grid: a missing bar = previous close for O/H/L/C, volume 0 (`sol_core.data.regularize`). Pattern/series metrics treat < 0.8·window real bars as `insufficient_history`.
- `before_timestamp` test was inconclusive (the probed pool was younger than 3 days) → re-test on an old pool before L2 relies on it; L2 uses `limit=1000` without it.

**H3 — holders: CONFIRMED (per-token cost).**
- `/onchain/networks/solana/tokens/{mint}/info` (Analyst) returns `holders`, `gt_score`, `is_honeypot`, mint/freeze authority; `/top_holders` and `/holders_chart` also work.
- **Decision:** new cost class `token_info` (1 credit per token, cached 1 h): `holders_count`, `top10_holders_pct`, `gt_score` become available and are evaluated after `hard_snapshot`, only for candidates. Contract change logged in `docs/contracts-changelog.md`.

**H4 — WebSocket:** not tested; default stays — SolanaSerf polls the shared snapshot.

## H5 compiler eval — 2026-12-09 03:24 UTC

- model: deepseek/deepseek-v4.1-flash-1017
- accuracy: 39/40 = 98% (target ≥ 85%)
- FAIL: rounded top forming on 1h → errors=["query.patterns.0: Value error, source 'library' requires its field"]

## H6 DTW eval — 2026-12-09 (58 labeled windows, labeled blind in tools/dtw_labeler.html)

| Algorithm | Overall AUC | steady_uptrend | v_recovery | pump_and_dump | double_bottom |
|---|---|---|---|---|---|
| dtw (band 0.1) | **0.938** | 1.00 | 0.91 | 0.97 | 0.64 |
| euclidean | 0.958 | 1.00 | 0.96 | 0.97 | 0.61 |
| pearson | 0.958 | 1.00 | 0.96 | 0.97 | 0.61 |

- Label counts: steady_uptrend 8+/7−, v_recovery 7+/8−, pump_and_dump 4+/10−, double_bottom 3+/11−.

## Gate G2 decisions (2026-12-09)

- **H5 PASSED:** 39/40 = 98% with `deepseek/deepseek-v4.1-flash-1017` via OpenRouter. The single miss was a pattern
  object without `library_id`; the retry loop handles this class of error in production (the eval counts first-pass+retry).
- **H6 PARTIAL — discrimination yes, precision no.** AUC 0.938 is inflated by the design: negatives were random
  low-similarity windows (DTW 0.04–0.48), so separating them was easy. What matters for users is whether results above the
  threshold look like the named figure. Among the high-similarity windows (≈0.77–0.98) the labeler said "yes" to:
  steady_uptrend 8/8, v_recovery 7/8, pump_and_dump 4/7, double_bottom 2/7 — and reported that **none** of the windows was a
  clean, textbook figure (only a few pumps and uptrends were obvious).
  DTW similarity of windows labeled YES vs NO (top candidates):
  - steady_uptrend YES 0.88–0.98, NO ≤ 0.28
  - v_recovery YES 0.78–0.91, NO 0.83 (one) and ≤ 0.45
  - pump_and_dump YES 0.81–0.83, NO 0.76–0.81 (overlap)
  - double_bottom YES 0.51–0.78, NO 0.77–0.83 (inverted: the highest-scored windows were NOT double bottoms)
- **Conclusion:** shape similarity alone is reliable for simple shapes (trend, V) and **not** for multi-leg figures
  (double bottom, cup & handle, pump & dump, flags). DTW with band 0.1 at threshold 0.8 is too permissive for them.
  Follow-up work is tracked as "H6b" (structural validators + calibrated thresholds + synthetic recall test).
- Release `sol-core v0.1.0`.

## H6b — shape precision (C6), 2026-12-09

Changes: structural validators for all 10 templates (rule checks with numbers, shown in explanations); multi-scale
end-anchored matching (7 window lengths in ±`time_flex`=30%); per-template thresholds calibrated on the random-walk null
(DTW p95 reaches 0.70–0.87, so the old flat 0.8 sat inside the noise; `steady_uptrend` → 0.87, others 0.8 + structure).

Synthetic acceptance run (`python -m sol_core.patterns.eval_synthetic --pooled`, 3 seeds × 60 planted / 400 random walks;
planted = noise 0.4%/bar, time-warp ±20%, 48–80 bars):

| Template | Recall | FPR on random walks |
|---|---|---|
| double_bottom | 0.99 | 0.020 |
| cup_and_handle | 0.99 | 0.034 |
| bull_flag | 0.99 | 0.023 |
| accumulation_range | 0.83 | 0.018 |
| breakout_after_consolidation | 1.00 | 0.020 |
| v_recovery | 1.00 | 0.037 |
| pump_and_dump | 1.00 | 0.017 |
| steady_uptrend | 1.00 | 0.033 |
| rounded_top | 1.00 | 0.042 |
| volume_spike | 1.00 | 0.000 |

On the recorded fixtures the engine now accepts only a handful of windows per template (≈0.1–2% of windows).
**Pending human check:** precision by eye on `tools/pattern_review.html` (every accepted window with its structural numbers).
First visual pass by the core lane: double-bottom hits are mostly plausible W/U shapes; cup-and-handle hits are weak.

## H6c — human review of accepted windows and tuning (C7), 2026-12-09

Review of all 65 windows the engine accepted on recorded 15m fixtures (`fixtures/labels/pattern_review.json`,
"is this really the figure?"): **34/65 = 52% overall**.

| Template | Review (real/accepted) | After C7 tuning (in-sample) | Status |
|---|---|---|---|
| volume_spike | 7/8 | 7/8 | stable |
| steady_uptrend | 5/6 | 5/6 | stable |
| pump_and_dump | 4/5 | 4/5 | stable |
| breakout_after_consolidation | 5/8 | 5/5 | stable (base range ≤ 5.5%, breakout ≥ 10%) |
| v_recovery | 3/5 | 3/3 | stable (bottom at 35–65% of window, drop ≥ 15%) |
| rounded_top | 4/7 | 4/5 | stable (peak at 30–55%) |
| cup_and_handle | 2/5 | — | **beta** (rounded bottom ≥ 0.45, bottom ≤ 60%) |
| bull_flag | 2/8 | — | **beta** (pole ≥ 20%) |
| double_bottom | 1/5 | — | **beta** (one positive — nothing to tune on) |
| accumulation_range | 1/8 | — | **beta** (checks do not separate real from not) |

- The "after tuning" column is **in-sample** (the same windows were used to pick thresholds) — it is not an unbiased
  precision estimate. Out-of-sample check: record fresh fixtures on another day and repeat `tools/pattern_review.html`.
- Beta templates stay searchable but every result carries the warning `beta_pattern:<id>`, `/patterns` exposes
  `status`/`review`, and the compiler only uses them when the user names the figure, adding an explicit caveat.
- Synthetic acceptance after tuning (pooled): recall ≥ 0.83, FPR on random walks ≤ 0.033 for every template.
- **Demo guidance:** chart-figure search is credible for volume spikes, steady uptrends, pump-and-dumps, breakouts after
  consolidation, V-recoveries and rounded tops; lead with behavioral/analytics queries.

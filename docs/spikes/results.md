# Spike results (H1–H8)

Hypotheses are defined in `docs/superpowers/specs/2026-12-09-solanascope-design.md` §5.
`scripts/spikes.py` appends its sections below automatically.

## H4 — CoinGecko WebSocket (manual)

- [ ] Which channels exist for on-chain pools (OHLCV / trades / pool updates)?
- [ ] How are credits counted for WebSocket messages on the Analyst plan?
- [ ] Record 10 minutes for 3 pools to `fixtures/_raw/ws_sample.jsonl` (not committed).
- Decision (default: SolanaSerf polls the snapshot, no WebSocket): _TBD_

"""Build tools/pattern_review.html: every recorded-fixture window the engine now ACCEPTS as a figure (similarity ≥ the
template threshold and structure confirmed), with the structural numbers. Use it to judge precision by eye.

Windows are end-anchored every 8 bars of 15m history (non-overlapping per pool and template, best first, ≤ 8 per template).
Usage: python scripts/make_pattern_review.py  -> open tools/pattern_review.html
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from sol_core.data.fixtures import FixtureProvider
from sol_core.math.similarity import pattern_similarity
from sol_core.patterns.library import default_library
from sol_core.patterns.structure import validate_structure

ROOT = Path(__file__).resolve().parents[1]
SCALES = np.linspace(0.7, 1.3, 7)
WB, STEP, PER_TEMPLATE = 64, 8, 8


def find_accepted(fixtures: Path) -> list[dict]:
    prov, lib = FixtureProvider(fixtures), default_library()
    series = {}
    for f in sorted((fixtures / "ohlcv").glob("*_15m.json")):
        pool = f.name.rsplit("_", 1)[0]
        o = prov.get_ohlcv(pool, "15m", limit=1000)
        if o is not None and len(o) >= 100:
            series[pool] = o
    symbols = {p.pool_address: p.symbol for p in prov.get_universe().pools}
    out = []
    for t in lib.list():
        q = np.array(t.points)
        hits = []
        for pool, o in series.items():
            data = o.volume if t.default_series == "volume" else o.close
            for end in range(84, len(data) + 1, STEP):
                best = None
                for k in SCALES:
                    n = round(WB * k)
                    cand = data[end - n:end]
                    s = pattern_similarity(q, cand, "dtw", 0.1)
                    if s is None or s < t.default_min_similarity:
                        continue
                    st = validate_structure(t.id, cand)
                    if st.ok is False:
                        continue
                    if best is None or s > best[0]:
                        best = (s, n, st)
                if best:
                    hits.append((best[0], pool, end, best[1], best[2]))
        hits.sort(key=lambda h: -h[0])
        chosen: list = []
        for h in hits:
            if len(chosen) >= PER_TEMPLATE:
                break
            if all(c[1] != h[1] or abs(c[2] - h[2]) >= WB for c in chosen):
                chosen.append(h)
        for s, pool, end, n, st in chosen:
            o = series[pool]
            data = o.volume if t.default_series == "volume" else o.close
            ctx_start = max(0, end - n - 24)
            out.append({"template": t.id, "name": t.name, "pool": pool, "symbol": symbols.get(pool, pool[:6]),
                        "similarity": round(s, 3), "bars": n, "end_ts": int(o.ts[end - 1]),
                        "context": [float(x) for x in data[ctx_start:end]], "window_from": end - n - ctx_start,
                        "checks": [{"name": c.name, "value": c.value, "threshold": c.threshold} for c in st.checks] if st else []})
    return out


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Pattern review — accepted figures</title><style>
body{background:#0B0B12;color:#E5E7EB;font:13px/1.4 Inter,system-ui,sans-serif;padding:24px;margin:0}h2{font-size:15px;margin:24px 0 8px;color:#8B5CF6}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(380px,1fr));gap:12px}.card{background:#14141F;border-radius:10px;padding:10px}
.muted{color:#9CA3AF}.checks{font-family:ui-monospace,monospace;font-size:11px;color:#9CA3AF}.btn{background:#23233a;color:#E5E7EB;border:0;border-radius:6px;padding:4px 10px;cursor:pointer;margin-right:6px}
.card.yes{outline:2px solid #2DD4BF}.card.no{outline:2px solid #F43F5E}</style></head><body>
<h1 style="font-size:18px">Figures the engine accepts in your recorded data</h1>
<div class="muted">Grey = context before the window, teal = matched window. Mark each: is this really the figure? <span id="score"></span>
<button class="btn" onclick="exportJson()">Export review JSON</button><span id="msg" class="muted"></span></div>
<div id="root"></div><script>
const D = __DATA__; const marks = {}; try { Object.assign(marks, JSON.parse(localStorage.getItem('patternReview') || '{}')); } catch (e) {}
function poly(vals, w, h, from) { const mn = Math.min(...vals), mx = Math.max(...vals), r = (mx - mn) || 1;
  const pts = vals.map((v, i) => [6 + i * (w - 12) / (vals.length - 1), h - 6 - (v - mn) / r * (h - 12)]);
  const s = a => a.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
  return `<svg width="${w}" height="${h}"><polyline fill="none" stroke="#4b5563" stroke-width="1.5" points="${s(pts.slice(0, from + 1))}"/>
    <polyline fill="none" stroke="#2DD4BF" stroke-width="2" points="${s(pts.slice(from))}"/></svg>`; }
function render() { const root = document.getElementById('root'); root.innerHTML = ''; const by = {};
  D.forEach((d, i) => (by[d.name] = by[d.name] || []).push([d, i]));
  for (const [name, items] of Object.entries(by)) { root.insertAdjacentHTML('beforeend', `<h2>${name} — ${items.length} accepted</h2><div class="grid" id="g-${name}"></div>`);
    const g = document.getElementById('g-' + name);
    for (const [d, i] of items) { g.insertAdjacentHTML('beforeend', `<div class="card ${marks[i] === 1 ? 'yes' : marks[i] === 0 ? 'no' : ''}">
      <div><b>${d.symbol}</b> <span class="muted">sim ${d.similarity} · ${d.bars} bars · ${new Date(d.end_ts * 1000).toISOString().slice(0, 16)}Z</span></div>
      ${poly(d.context, 360, 120, d.window_from)}
      <div class="checks">${d.checks.map(c => `${c.name}=${c.value} (${c.threshold})`).join(' · ')}</div>
      <div style="margin-top:6px"><button class="btn" onclick="mark(${i},1)">Real figure</button><button class="btn" onclick="mark(${i},0)">Not really</button></div></div>`); } }
  const v = Object.values(marks); document.getElementById('score').textContent = v.length ? `Precision so far: ${v.filter(x => x).length}/${v.length}` : ''; }
function mark(i, v) { marks[i] = v; try { localStorage.setItem('patternReview', JSON.stringify(marks)); } catch (e) {} render(); }
function exportJson() { const rows = D.map((d, i) => i in marks ? {template: d.template, pool: d.pool, end_ts: d.end_ts, bars: d.bars,
    similarity: d.similarity, real: marks[i] === 1} : null).filter(Boolean);
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(rows, null, 1)], {type: 'application/json'}));
  a.download = 'pattern_review.json'; a.click(); document.getElementById('msg').textContent = ' saved pattern_review.json → fixtures/labels/'; }
render();
</script></body></html>"""


def main() -> None:
    acc = find_accepted(ROOT / "fixtures")
    out = ROOT / "tools" / "pattern_review.html"
    out.write_text(PAGE.replace("__DATA__", json.dumps(acc)), encoding="utf-8")
    from collections import Counter
    print(dict(Counter(a["template"] for a in acc)), "->", out)


if __name__ == "__main__":
    main()

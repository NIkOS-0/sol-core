"""Build tools/dtw_labeler.html: a blind labeling page for hypothesis H6.

For each price template we pick windows from the recorded 15m fixtures: the 8 most similar (by Pearson, cheap) and 7
random low-similarity ones, shuffled together. The page never shows similarity values.
Usage: python scripts/make_dtw_labeler.py  ->  open tools/dtw_labeler.html in a browser, label, export JSON
       save the export as fixtures/labels/dtw_labels.json, then: python -m sol_core.math.eval_dtw
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np

from sol_core.data.fixtures import FixtureProvider
from sol_core.math.similarity import sliding_similarity
from sol_core.patterns.library import default_library

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ["double_bottom", "v_recovery", "steady_uptrend", "pump_and_dump"]
WB, TF, TOP, RANDOM, STRIDE = 64, "15m", 8, 7, 4


def build_windows(fixtures: Path, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    prov, lib = FixtureProvider(fixtures), default_library()
    series = {}
    for f in sorted((fixtures / "ohlcv").glob(f"*_{TF}.json")):
        pool = f.name.rsplit("_", 1)[0]
        o = prov.get_ohlcv(pool, TF, limit=1000)
        if o is not None and len(o) >= WB * 2:
            series[pool] = o
    out: list[dict] = []
    for tid in TEMPLATES:
        q = np.array(lib.get(tid).points)
        cands = []
        for pool, o in series.items():
            sims = sliding_similarity(q, o.close, "pearson", stride=STRIDE)
            for i, s in enumerate(sims):
                if not np.isnan(s):
                    end = WB - 1 + i * STRIDE
                    cands.append((float(s), pool, end))
        cands.sort(reverse=True)
        picked, used = [], {}
        for _s, pool, end in cands:
            if len(picked) == TOP:
                break
            if all(abs(end - e) >= WB for e in used.get(pool, [])):
                picked.append((pool, end))
                used.setdefault(pool, []).append(end)
        low = cands[len(cands) // 2:]
        for _s, pool, end in rng.sample(low, min(RANDOM, len(low))):
            picked.append((pool, end))
        for pool, end in picked:
            o = series[pool]
            closes = o.close[end - WB + 1: end + 1]
            out.append({"template": tid, "pool": pool, "timeframe": TF, "end_ts": int(o.ts[end]), "window_bars": WB,
                        "series": [round(float(x), 10) for x in closes]})
    rng.shuffle(out)
    return out


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>SolanaScope — DTW labeling (H6)</title>
<style>
body{background:#0B0B12;color:#E5E7EB;font:14px/1.4 Inter,system-ui,sans-serif;margin:0;padding:24px}
h1{font-size:18px;margin:0 0 4px}.muted{color:#9CA3AF}.bar{position:sticky;top:0;background:#0B0B12;padding:8px 0 12px;z-index:2;display:flex;gap:12px;align-items:center}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px}
.card{background:#14141F;border:1px solid #23233a;border-radius:10px;padding:12px}.card.yes{border-color:#2DD4BF}.card.no{border-color:#F43F5E}.card.skip{opacity:.5}
.row{display:flex;gap:10px;align-items:center}.tpl{width:120px}.btn{background:#23233a;color:#E5E7EB;border:0;border-radius:6px;padding:6px 12px;cursor:pointer}
.btn.y{background:#134e4a}.btn.n{background:#4c1d24}.btn.p{background:#8B5CF6}svg{display:block}
</style></head><body>
<h1>Does the chart on the right look like the pattern on the left?</h1>
<div class="muted">Judge the shape only. Keys: <b>Y</b> yes · <b>N</b> no · <b>S</b> skip (applies to the first unlabeled card). No scores are shown on purpose.</div>
<div class="bar"><span id="prog"></span><button class="btn p" onclick="exportJson()">Export labels JSON</button><button class="btn" onclick="copyJson()">Copy JSON</button><span id="msg" class="muted"></span></div>
<div class="grid" id="grid"></div>
<script>
const DATA = __DATA__; const TPL = __TPL__;
const labels = {}; try { Object.assign(labels, JSON.parse(localStorage.getItem('h6labels') || '{}')); } catch (e) {}
function path(vals, w, h, pad) { const mn = Math.min(...vals), mx = Math.max(...vals), r = (mx - mn) || 1;
  return vals.map((v, i) => `${(pad + i * (w - 2 * pad) / (vals.length - 1)).toFixed(1)},${(h - pad - (v - mn) / r * (h - 2 * pad)).toFixed(1)}`).join(' '); }
function svg(vals, w, h, color) { return `<svg width="${w}" height="${h}"><polyline fill="none" stroke="${color}" stroke-width="2" points="${path(vals, w, h, 6)}"/></svg>`; }
function render() { const g = document.getElementById('grid'); g.innerHTML = '';
  DATA.forEach((d, i) => { const l = labels[i]; const c = document.createElement('div');
    c.className = 'card ' + (l === 1 ? 'yes' : l === 0 ? 'no' : l === -1 ? 'skip' : '');
    c.innerHTML = `<div class="row"><div class="tpl"><div class="muted">${TPL[d.template].name}</div>${svg(TPL[d.template].points, 120, 70, '#8B5CF6')}</div>
      <div>${svg(d.series, 270, 120, '#2DD4BF')}</div></div>
      <div class="row" style="margin-top:8px"><button class="btn y" onclick="lab(${i},1)">Yes</button><button class="btn n" onclick="lab(${i},0)">No</button>
      <button class="btn" onclick="lab(${i},-1)">Skip</button><span class="muted">#${i + 1}</span></div>`; g.appendChild(c); });
  const done = Object.keys(labels).length; document.getElementById('prog').textContent = `${done} / ${DATA.length} labeled`; }
function lab(i, v) { labels[i] = v; try { localStorage.setItem('h6labels', JSON.stringify(labels)); } catch (e) {} render(); }
document.addEventListener('keydown', e => { const k = e.key.toLowerCase(); const v = k === 'y' ? 1 : k === 'n' ? 0 : k === 's' ? -1 : null;
  if (v === null) return; const i = DATA.findIndex((_, j) => !(j in labels)); if (i >= 0) lab(i, v); });
function rows() { return DATA.map((d, i) => labels[i] === 0 || labels[i] === 1 ? {template: d.template, pool: d.pool, timeframe: d.timeframe,
  end_ts: d.end_ts, window_bars: d.window_bars, label: labels[i]} : null).filter(Boolean); }
function exportJson() { const b = new Blob([JSON.stringify(rows(), null, 1)], {type: 'application/json'}); const a = document.createElement('a');
  a.href = URL.createObjectURL(b); a.download = 'dtw_labels.json'; a.click(); document.getElementById('msg').textContent = 'Saved dtw_labels.json → put it in fixtures/labels/'; }
function copyJson() { navigator.clipboard.writeText(JSON.stringify(rows(), null, 1)).then(() => document.getElementById('msg').textContent = 'Copied'); }
render();
</script></body></html>"""


def main() -> None:
    windows = build_windows(ROOT / "fixtures")
    lib = default_library()
    tpl = {t: {"name": lib.get(t).name, "points": list(lib.get(t).points)} for t in TEMPLATES}
    out = ROOT / "tools" / "dtw_labeler.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", json.dumps(windows)).replace("__TPL__", json.dumps(tpl)), encoding="utf-8")
    print(f"{len(windows)} windows -> {out}")


if __name__ == "__main__":
    main()

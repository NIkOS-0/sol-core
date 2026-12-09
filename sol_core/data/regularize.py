"""Fill OHLCV gaps (periods without trades) with flat bars so series sit on a continuous time grid."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from sol_core.data.types import TIMEFRAME_SECONDS, Ohlcv


def regularize(o: Ohlcv) -> Ohlcv:
    """A gap of k*step (k>1) between bars is filled with k-1 bars: O=H=L=C=previous close, volume 0.
    Diffs that are not whole multiples of the step are left untouched."""
    if len(o) < 2:
        return o
    step = TIMEFRAME_SECONDS[o.timeframe]
    ts, op, hi, lo, cl, vo = [], [], [], [], [], []
    for i in range(len(o)):
        if i > 0:
            d = int(o.ts[i] - o.ts[i - 1])
            if d > step and d % step == 0:
                prev = o.close[i - 1]
                for k in range(1, d // step):
                    ts.append(int(o.ts[i - 1]) + k * step)
                    op.append(prev), hi.append(prev), lo.append(prev), cl.append(prev), vo.append(0.0)
        ts.append(int(o.ts[i]))
        op.append(o.open[i]), hi.append(o.high[i]), lo.append(o.low[i]), cl.append(o.close[i]), vo.append(o.volume[i])
    f = np.float64
    return replace(o, ts=np.array(ts, dtype=np.int64), open=np.array(op, f), high=np.array(hi, f),
                   low=np.array(lo, f), close=np.array(cl, f), volume=np.array(vo, f))

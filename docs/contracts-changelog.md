# Журнал изменений контрактов

Контракты замораживаются на гейте G1. Каждое изменение после этого — новая запись сверху.

| Дата (UTC) | Файл | Изменение | Причина | Затронутые дорожки | Автор |
|---|---|---|---|---|---|
| 2026-12-10 | `math/stats.py`, `metrics/catalog.py`, `metrics/registry.py` | `max_drawdown_pct` returns a **positive** depth (was negative); `MetricDef.min_value` (additive) and catalog field `min_value`; new warning `threshold_out_of_domain:<metric>` | Bug: `max_drawdown_pct lt 25` passed a token with a 77.75% drawdown (-77.75 < 25) | SolanaScope, SolanaSerf UIs (sign of the shown value); L2 history uses its own drawdown helper | core |
| 2026-12-09 | `data/types.py`, `data/provider.py`, `metrics/registry.py`, `data/parsers.py` | `TokenInfo`; `DataProvider.get_token_info(mint, priority)`; `MetricDef.cost` += `"token_info"`; `MetricContext.token_info()` | H3: holders/GT score only via per-token `/tokens/{mint}/info` | C2, C4, L1, P1 (без изменений API) | core lane (до G1) |
| 2026-12-09 | `data/regularize.py` (новый) | Провайдеры отдают OHLCV на непрерывной сетке (пропуск = flat bar, volume 0) | H2: бары без сделок отсутствуют | C4, L2 | core lane (до G1) |

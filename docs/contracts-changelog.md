# Журнал изменений контрактов

Контракты замораживаются на гейте G1. Каждое изменение после этого — новая запись сверху.

| Дата (UTC) | Файл | Изменение | Причина | Затронутые дорожки | Автор |
|---|---|---|---|---|---|
| 2026-12-09 | `data/types.py`, `data/provider.py`, `metrics/registry.py`, `data/parsers.py` | `TokenInfo`; `DataProvider.get_token_info(mint, priority)`; `MetricDef.cost` += `"token_info"`; `MetricContext.token_info()` | H3: holders/GT score only via per-token `/tokens/{mint}/info` | C2, C4, L1, P1 (без изменений API) | core lane (до G1) |
| 2026-12-09 | `data/regularize.py` (новый) | Провайдеры отдают OHLCV на непрерывной сетке (пропуск = flat bar, volume 0) | H2: бары без сделок отсутствуют | C4, L2 | core lane (до G1) |

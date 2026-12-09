# SolanaScope — дизайн хакатонной версии (Long Tail × CoinGecko)

Статус: черновик на утверждение · Дата: 2026-12-09 · Исходник: `SolanaScope_AI_Техническое_задание.docx` v1.0

## 1. Намерение

Построить поисковый движок по **поведению** токенов Solana: пользователь описывает, что должно происходить с активом,
LLM компилирует это в проверяемый DSL, а математическое ядро (не LLM) считает условия, сходство паттернов и ранжирование.

Почему сейчас: хакатон Long Tail (Superteam × CoinGecko), приём заявок до **15 декабря 2026, 23:59 UTC**,
объявление победителей 22 декабря. Подаёмся в **два трека двумя разными продуктами** на общей открытой библиотеке:

| Репозиторий | Трек | Продукт | Пользователь | Главная функция |
|---|---|---|---|---|
| `sol-core` | — (общая MIT-библиотека) | Движок: DSL, метрики, математика, CoinGecko-адаптер | разработчики | — |
| `SolanaScope` | Analytics, Data & Media | **SolanaScope** (web) | ресёрчер / автор X-тредов | поиск по поведению → проверяемые share-карточки, «что было дальше», ежедневный Behavior Report |
| `SolanaSerf` | Seeker Mobile Apps | **SolanaSerf** (Android) | мобильный трейдер мемкоинов | постоянные поисковые агенты + push, паттерн пальцем, агенты по холдингам кошелька |

Трек Trading **не подаём**: его фокус — действие и риск, а не аналитика; третий продукт не помещается в срок.

**Граница ответственности.** В `sol-core` живёт только то, что нужно обоим продуктам: DSL, каталог метрик, данные CoinGecko,
математика, каскад, ранжирование, объяснения, LLM-компилятор и общий FastAPI-роутер. Всё, что отличает продукт, живёт в его
репозитории: исторические исходы, снимки, Memo-аттестация, карточки и отчёты — в `SolanaScope`; авторизация через MWA,
агенты, уведомления и холдинги — в `SolanaSerf`. Так дифференциация продуктов видна прямо по коду.

Локальная раскладка: `I:\CoinGeckoHack` = репозиторий `sol-core`; `SolanaScope` и `SolanaSerf` создаются рядом
(соседние папки) и подключают ядро через `pip install -e ../CoinGeckoHack` до релиза `v0.1.0`.

### 1.1 Правила хакатона, которые формируют дизайн
- «One project, one track»; несколько треков допустимы только **разными проектами**. Подача одного проекта в несколько треков — дисквалификация.
  → Продукты различаются пользователем, главной функцией, интерфейсом и способом интеграции с Solana. Общий только движок, и это открыто указано в обоих README.
  → **До старта S5/S6 задать вопрос организаторам** в Telegram-группе билдеров (см. master plan, шаг 0.1).
- Обязательно: публичный GitHub, демо-видео ≤ 3 мин, README с разделами `How CoinGecko API is used` и `How Solana is used`, `.env.example` без ключей, 2–4 скриншота, атрибуция CoinGecko везде, где показаны данные.
- Seeker: нативное Android-приложение, scaffold через `npx solana-mobile@latest create`, рабочий connect + sign через Mobile Wallet Adapter, APK по ссылке из README, ключ CoinGecko только на бэкенде. Обёртки web/PWA отклоняются.
- Analytics: «оригинальный и точный инсайт, которым делятся»; отчёты сами по себе не засчитываются — подаётся инструмент, который их генерирует, плюс пример вывода.
- Дисквалифицируют: утёкшие ключи, сфабрикованные результаты.
- Бесплатный Analyst-ключ: **500 000 вызовов, 500 RPM**, доступ до 31.12; форму нужно подать до **12.12 23:59 UTC**. Ключ нельзя передавать и нельзя обходить лимиты.

## 2. Цели, не-цели, анти-цели

**Цели (MVP к 15.12):**
1. Один ввод на естественном языке выполняет аналитический, паттерновый и гибридный запрос по Solana-пулам из CoinGecko.
2. Интерпретация запроса видна и редактируема; каждое условие возвращает фактическое значение, источник и время.
3. Жёсткие условия — фильтр; гибкие — взвешенная оценка; сходство паттерна — отдельная метрика.
4. SolanaScope: постоянная ссылка + PNG-карточка, Memo-аттестация снимка в Solana, «что было дальше» по историческим аналогам, генератор ежедневного отчёта.
5. SolanaSerf: вход подписью через MWA, агенты на сохранённых запросах, push о новых совпадениях без дублей, рисование паттерна, агенты по холдингам кошелька.

**Не-цели (явно вне MVP):** Yellowstone gRPC и свои декодеры DEX; собственная агрегация свечей; ликвидации/деривативы;
backtesting с исполнением; маркетплейс паттернов; нейросетевые эмбеддинги; HNSW; секундные таймфреймы; оператор
`followed_by` / `sustained_for` (P1 после MVP); PostgreSQL/Redis/ClickHouse (заменены SQLite + память).

**Анти-цели (провал, даже если «работает»):**
- LLM придумывает числа или объяснения, не совпадающие с посчитанными значениями.
- Отсутствующее значение превращается в 0 или в «pass».
- Market cap молча подменяется FDV.
- Процент совпадения подаётся как вероятность роста.
- Ключ CoinGecko попадает в APK, фронтенд или git.
- Перерасход кредитов приводит к тому, что во время судейства (до 22.12) бэкенд отвечает 429.

## 3. Рассмотренные подходы

| Подход | Плюсы | Минусы | Решение |
|---|---|---|---|
| A. Две разные продукта на общей MIT-библиотеке | Два шанса на приз; честная дифференциация | Два UI за 6 дней | **Выбран** |
| B. Один продукт, один трек | Максимум качества | Один шанс | Запасной план, если организаторы ответят «нельзя» |
| C. Дублировать продукт в два репозитория | Дёшево | Прямо попадает под дисквалификацию | Отклонён |

Отдельно отклонено: Yellowstone в MVP (не влияет на критерии судей, съедает 2–3 дня); Trading-трек (требует слой действий).

## 4. Архитектура

```
                ┌──────────────── sol-core (Python 3.12, MIT) ────────────────┐
 NL text ──►  compiler/  ──► Query (DSL, pydantic) ──► engine/cascade ──► SearchResult
                │                  ▲                    │   ▲
                │  JSON Schema     │ metrics/registry   │   │ math/ (stats, indicators, similarity)
                ▼                  │                    ▼   │
             LLM (OpenAI-совм.)    │                 data/ DataProvider
                                   │          ┌────────────┴─────────────┐
                                   │   CoinGeckoProvider        FixtureProvider (офлайн)
                                   │   + BudgetGovernor + SqliteCache
                api/router.py — общие эндпоинты compile/execute/metrics/patterns/pools/health
                └──────────────────────────────────────────────────────────────────┘
        SolanaScope: FastAPI(app) + router ядра + snapshots/attest/history/reports + Vite React UI
        SolanaSerf: FastAPI(app) + router ядра + auth/agents/devices/holdings + Expo RN app (MWA)
```

Каждый продукт — модульный монолит: один процесс FastAPI + фоновый планировщик (APScheduler) в том же процессе.
Каждый продукт работает **на своём ключе CoinGecko** (ключи разных участников команды). Если в команде один человек — оба бэкенда делят один ключ и `DAILY_CREDIT_BUDGET` делится пополам.

### 4.1 Данные и бюджет (решающее ограничение)
- 500 000 кредитов до 31.12 ≈ 22 000 в сутки ≈ 15/мин в среднем. Пики до 500 RPM.
- **Вселенная**: `GET /onchain/pools/megafilter` с `networks=solana`, сортировка по объёму 24h, фильтр `reserve_in_usd_min=10000`, N страниц → `UNIVERSE_SIZE` (по умолчанию 300 пулов = 15 страниц по 20, спайк H1), обновление каждые `UNIVERSE_REFRESH_SEC=600`. Megafilter кешируется у поставщика 30 с.
- **Снапшот-метрики** (цена, mcap, FDV, ликвидность, объёмы и изменения цены по окнам m5/h1/h6/h24, buys/sells, buyers/sellers, возраст пула) берутся из ответа megafilter — **0 дополнительных вызовов** на поиск.
- **OHLCV** (`/onchain/networks/solana/pools/{addr}/ohlcv/{timeframe}`) — лениво, только для кандидатов, переживших дешёвые стадии каскада, не больше `OHLCV_FETCH_CAP=40` за поиск; кеш в SQLite с TTL = длительность бара.
- **Холдеры/топ-холдеры** — только если S0 подтвердит доступность на Analyst для Solana; иначе метрики регистрируются как `unavailable` и компилятор об этом сообщает.
- **BudgetGovernor**: токен-бакет `RPM_LIMIT=450` + суточный лимит `DAILY_CREDIT_BUDGET` (SolanaScope 9000, SolanaSerf 9000) с резервом 20% на период судейства; при исчерпании — поиск работает только по кешу и явно сообщает `budget_exhausted`.
- **Разработка офлайн**: ответы API записываются один раз (S0) в `sol-core/fixtures/`; все агенты и тесты работают через `FixtureProvider`.

### 4.2 DSL (контракт; точные типы — в плане S0, задача 3)
- `Query{version="1.0", network="solana", mode: analytics|pattern|hybrid, universe_filter, filters: ConditionGroup|None, patterns: [PatternSpec], ranking, missing_data_policy, limit, assumptions}`
- `universe_filter{mints, pool_addresses}` сужает поиск до заданных токенов (холдинги кошелька в SolanaSerf, «похожие на этот» в SolanaScope). Режим `onchain` из ТЗ в MVP не выделяется: ончейн-показатели из CoinGecko (buys/sells/buyers/sellers, холдеры) — обычные метрики.
- `ConditionGroup{op: AND|OR|NOT, items}`; `Condition{metric, op, value, value2, params, required, weight}`
- Операторы MVP: `gt, gte, lt, lte, between, crosses_above, crosses_below, increasing, decreasing`.
- `PatternSpec{source: library|drawn|token_window, ..., series: price|volume, timeframe, window_bars, algorithm: dtw|euclidean|pearson, band, min_similarity, weight, invert}`.

### 4.3 Каталог метрик MVP
Снапшот (`cost=free`): `price_usd, market_cap_usd, fdv_usd, liquidity_usd, volume_usd[w], price_change_pct[w], buys[w], sells[w], buyers[w], sellers[w], pool_age_hours`, где `w ∈ {m5,h1,h6,h24}`.
Производные бесплатные: `relative_volume{window=h1, baseline=h24}`, `buy_sell_count_ratio[w]`, `buyer_seller_ratio[w]`, `volume_to_mcap[w]`, `volume_to_liquidity[w]`, `percentile_rank{metric}` (кросс-секционный по вселенной).
Серийные (`cost=ohlcv`): `rsi{period=14,tf}`, `ema{period,tf}`, `sma{period,tf}`, `macd_hist{tf}`, `atr_pct{period=14,tf}`, `bb_width{period=20,tf}`, `roc{period,tf}`, `zscore_volume{lookback,tf}`, `max_drawdown_pct{lookback,tf}`, `volatility_pct{lookback,tf}`.
Условные (по итогам S0): `holders_count`, `top10_holders_pct`, `gt_score`.

Правила: `market_cap_usd` может отсутствовать у мемкоинов — тогда `unknown`, **никогда не FDV**. Каждое значение несёт `source`, `as_of`, `unit`, `methodology_version`.

Формула `relative_volume(h1, h24)` = `volume_usd[h1] / ((volume_usd[h24] − volume_usd[h1]) / 23)` — текущий час против среднего часа предыдущих 23 часов (`exclude_current_window=true`). Знаменатель 0 → `unknown`.

### 4.4 Каскад и оценка
Стадии (имена фиксированы, показываются в UI): `universe → data_available → hard_snapshot → soft_snapshot_prerank → ohlcv_fetch → hard_series → pattern_prefilter → pattern_exact → ranked`.
- Сначала бесплатные условия, затем OHLCV. Для запроса без паттернов стадии `pattern_*` пропускаются.
- Кандидаты, не попавшие в `OHLCV_FETCH_CAP`, получают статус `not_evaluated_budget` и считаются в отчёте каскада, а не молча теряются.
- Условие возвращает `pass | fail | unknown`. AND: любой `fail` → fail; иначе любой `unknown` → unknown. OR: любой `pass` → pass; иначе любой `unknown` → unknown. NOT: меняет pass↔fail, unknown остаётся unknown.
- `missing_data_policy=exclude`: `unknown` на жёстком условии исключает; `include_unknown`: оставляет с пометкой.
- Сходство паттерна: z-нормализация обоих рядов, DTW с полосой Сакоэ–Тибы `band·n`, евклидова стоимость; `similarity = clip(1 − d / (2·√n), 0, 1)` (для z-нормированных рядов это совпадает с корреляционной шкалой: ρ=1 → 1, ρ=−1 → 0). Префильтр: LB_Keogh по той же нормировке.
- Итог: `analytics_match = Σ wᵢ·sᵢ / Σ wᵢ` по гибким условиям (sᵢ ∈ {0,1}; unknown исключается из числителя и знаменателя и снижает coverage); `pattern_similarity` — взвешенное среднее по паттернам; `final_score = (w_a·analytics_match + w_p·pattern_similarity)/(w_a+w_p)` только для участвующих частей. Для чисто фильтрующего запроса `final_score = None`, ранжирование по `ranking.metric`.
- `data_coverage = evaluated_conditions / total_conditions` (включая паттерны).

### 4.5 LLM Query Compiler
- OpenAI-совместимый клиент (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`; OpenRouter по умолчанию), structured output по JSON Schema из `Query`.
- Промпт генерируется из реестра метрик (id, единицы, параметры, доступность). Модель обязана вернуть `assumptions[]` для каждого неоднозначного места («большой объём» → `relative_volume ≥ 3` + допущение).
- Валидация: pydantic + семантическая (метрика существует и доступна, параметры допустимы, единицы, `between` с `value2 > value`). Одна повторная попытка с текстом ошибок, затем ошибка пользователю.
- LLM никогда не исполняет код/SQL и не видит рыночных данных.
- Набор для оценки: 40 запросов с эталонным DSL; цель ≥ 85% точного совпадения нормализованного набора условий.

### 4.6 SolanaScope (Analytics)
- Поиск → результаты → «Share»: снимок (`query`, топ-20 совпадений с ConditionResult, `as_of`, версия ядра) сохраняется, считается `sha256` канонического JSON. Страница `/s/{id}` и `/api/v1/snapshots/{id}/card.png` (1200×630, атрибуция «Data: CoinGecko»).
- **Аттестация**: пользователь подписывает Memo-транзакцию (`SPL Memo`, текст `solanascope:v1:{sha256}`) через Wallet Adapter (Phantom/Solflare), сеть `SOLANA_CLUSTER` (devnet по умолчанию). Бэкенд проверяет транзакцию через RPC `getTransaction` и показывает «Attested at slot X by {pubkey}». Изменённый снимок не совпадёт по хешу.
- **What happened next**: для паттерна/сценария ищутся исторические совпадения в OHLCV `1h` (до 1000 баров на пул) по вселенной; совпадение в момент t определяется только по данным ≤ t; доходности через +4h/+24h/+72h; показываются n, медиана, p10, p90, доля положительных, медианная макс. просадка. При n < 20 — «недостаточно наблюдений», статистика не показывается. Явная плашка о смещении выживших (CoinGecko может не отдавать мёртвые пулы).
- **Behavior Report**: ежедневно в 12:00 UTC прогон 6 сценариев из библиотеки, сохранение Markdown + карточек; страница `/reports/{date}`; кнопка «Copy as X thread».

### 4.7 SolanaSerf (Seeker)
- Expo-приложение из шаблона `npx solana-mobile@latest create`. Экраны: Connect, Search, Results, Draw, Agents, Agent detail (таймлайн совпадений), Inbox.
- Вход: `POST /auth/nonce` → MWA `signMessages` над текстом `SolanaSerf sign-in\nnonce:{nonce}\nissued:{iso}` → `POST /auth/verify` (ed25519, PyNaCl) → bearer-токен на 7 дней.
- Агент = сохранённый `Query` + `interval_min ∈ {5,15,60}` + `cooldown_min`. Планировщик пересчитывает агентов на общем снапшоте вселенной (агенты на одной вселенной не тратят кредиты на снапшот). Новое совпадение = пул, которого не было в предыдущем прогоне и который не уведомлялся в течение `cooldown_min`. Push через Expo Push Service (FCM). Fallback, если FCM не заведётся: Inbox с опросом при открытии приложения.
- «Мои холдинги»: RPC `getTokenAccountsByOwner` по Token и Token-2022 → mint → пул из вселенной → шаблон агента «distribution on my holdings».
- Рисование: жест по SVG-канве → массив точек → ресемплинг до 64 → `PatternSpec(source="drawn")`.
- Бонус (если останется время): проверка Seeker Genesis Token → лимит агентов 10 вместо 3.

## 5. Гипотезы для проверки в S0 (решающие развилки)

| # | Гипотеза | Как проверяем | Если неверна |
|---|---|---|---|
| H1 | Megafilter по Solana отдаёт ≥ 100 пулов на страницу и поля buys/sells/buyers/sellers по окнам | Запрос + запись фикстуры, подсчёт полей | Вселенная = trending + top pools by network; метрики buyers/sellers → unavailable |
| H2 | Pool OHLCV даёт 1000 баров `5m`/`1h` за 1 вызов, в т.ч. для мелких пулов | 10 пулов разной ликвидности | Уменьшить `window_bars`, история только `1h` |
| H3 | Холдеры/топ-холдеры Solana доступны на Analyst | Вызов эндпоинтов token info / holders | Метрики холдеров → `unavailable`, убрать из демо |
| H4 | WebSocket на Analyst стримит свечи/сделки пулов и экономит кредиты | Подключение, 10 мин записи | SolanaSerf работает опросом по снапшоту |
| H5 | LLM компилирует ≥ 85% эталонных запросов | `sol_core.compiler.eval` на 40 запросах | Добавить few-shot / сузить грамматику / шаблонные кнопки |
| H6 | DTW-сходство различает размеченные позитивы и негативы (AUC ≥ 0.8) | 30+30 окон из фикстур | Перейти на корреляцию + LB_Keogh, поднять `min_similarity` |
| H7 | Шаблон solana-mobile + MWA + Fake Wallet в эмуляторе собирается и подписывает за ≤ 2 ч | Спайк в `SolanaSerf` | Kotlin-шаблон или упрощение UI |
| H8 | Expo push (FCM v1) доставляется на эмулятор/устройство | Тестовый пуш | Inbox + опрос |

Ошибка в ТЗ, учтённая здесь: п. 11.3 — 10 000 × 128 × 16 × 3 × 4 байта ≈ **0,25 ГБ**, а не 4,92 ГБ. Память не является ограничением; ограничение — кредиты API.

## 6. Решения, оставленные исполнителю
Вёрстка и визуальный стиль в рамках «тёмный терминал, фиолетовый/бирюзовый»; формулировки UI-текстов; выбор LLM-модели под бюджет;
внутреннее устройство SQLite-схем (кроме полей, перечисленных в планах); формат Markdown отчёта.

## 7. Мои решения (проверьте при чтении)
- SQLite вместо PostgreSQL/Redis; один процесс FastAPI + APScheduler на продукт.
- Python-ядро как pip-пакет из git-тега `sol-core`; продукты подключают его через `pip install -e ../sol-core` в разработке и `git+https://…@v0.1.0` в релизе.
- Сеть по умолчанию для Memo и MWA — devnet (разрешено правилами); переключается `SOLANA_CLUSTER`.
- Push через Expo Push Service.
- Внутренние документы — по-русски, README репозиториев для судей — по-английски.

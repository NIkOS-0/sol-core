# AGENTS.md — sol-core

Репозиторий `sol-core` (https://github.com/NIkOS-0/sol-core, на диске `I:\CoinGeckoHack`) — общая MIT-библиотека `sol_core`
для двух продуктов: **SolanaScope** (web, трек Analytics) и **SolanaSerf** (Android, трек Seeker).

Перед работой прочитай:
1. `docs/superpowers/specs/2026-12-09-solanascope-design.md` — что и зачем строим.
2. `I:\CoinGeckoHack\docs\superpowers\plans\2026-12-09-00-master-plan.md` — дорожки, гейты, правила.
3. План своей дорожки: `I:\CoinGeckoHack\docs\superpowers\plans\core\C<N>-*.md`.

**Планы и скиллы в `.gitignore`.** В git worktree их нет — читай и отмечай чекбоксы по абсолютному пути в основной папке `I:\CoinGeckoHack`.

## Правила
- Работай в ветке `lane/<ID>` в отдельном worktree. Мерж в `main` — через ревью.
- Python 3.12, `pydantic>=2.7`, `numpy>=1.26`, `httpx>=0.27`, `fastapi>=0.115`, `openai>=1.40`; тесты — `pytest`, `respx`.
- Distribution name — `sol-core`, import — `sol_core`.
- Замороженные контракты (после гейта G1): `sol_core/dsl/models.py`, `sol_core/data/types.py`,
  `sol_core/metrics/registry.py`, `sol_core/engine/results.py`, `sol_core/api/schemas.py`.
  Любое изменение → запись в `docs/contracts-changelog.md` и явное упоминание в PR.
- Тесты не ходят в сеть. CoinGecko — `FixtureProvider` / `respx`; LLM — `FakeLLMClient`.
- `None` означает «нет данных» и никогда не превращается в 0. `market_cap_usd` никогда не подменяется `fdv_usd`.
- Никаких ключей в коде, тестах, фикстурах и логах. Фикстуры перед коммитом прогоняются через `scripts/scrub_fixtures.py`.
- Перед PR: `ruff check . && pytest -q`.
- В ядро не добавляются функции, которые нужны только одному продукту (история исходов, снимки, агенты, авторизация) —
  они живут в `SolanaScope` / `SolanaSerf`.

## Карта пакета
```
sol_core/
  dsl/        models.py (Query и др.), schema.py (JSON Schema для LLM)
  data/       types.py, provider.py (Protocol), parsers.py, fixtures.py, coingecko.py, budget.py, cache.py
  math/       stats.py, indicators.py, similarity.py, resample.py, eval_dtw.py
  patterns/   library.py
  metrics/    registry.py (типы), catalog.py (default_registry)
  engine/     results.py, evaluate.py, cascade.py, ranking.py, explain.py, patterns.py
  compiler/   llm.py, prompt.py, validate.py, compiler.py, examples.py, eval/ (cases.jsonl, __main__.py)
  api/        schemas.py, deps.py, router.py
fixtures/     записанные ответы CoinGecko (без ключей), samples/ для UI
scripts/      record_fixtures.py, scrub_fixtures.py, spikes.py, smoke_live.py, make_samples.py, setup-repos.ps1
```

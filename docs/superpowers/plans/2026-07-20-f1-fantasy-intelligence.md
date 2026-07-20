# F1 Fantasy Intelligence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add explainable next-race forecasts, price-direction probabilities, legal lineup optimization, and personalized transfer/Boost/Chip recommendations to the verified foundation application.

**Architecture:** Pure forecasting and optimization interfaces consume normalized history and event context, then persist versioned outputs. Personal teams are local domain records; the frontend edits them through typed APIs and explains every recommendation.

**Tech Stack:** Python 3.9+, NumPy, SciPy where needed, FastAPI, SQLAlchemy, pytest, React 19, TypeScript, TanStack Query, ECharts, Vitest, Playwright.

## Global Constraints

- Every forecast stores its input snapshot IDs, model version and random seed.
- Rolling backtests may use only data available before the target event.
- Price output is probabilistic because the official formula is not public.
- Every recommended lineup must pass an independent legality validator.
- Extra transfers are recommended only when conservative net gain exceeds the 10-point penalty and uncertainty buffer.
- Personal teams remain local; no account credentials are stored.

---

### Task 1: Forecast contracts, interpretable baseline, and backtest

**Files:**
- Create: `backend/app/forecasting/__init__.py`
- Create: `backend/app/forecasting/models.py`
- Create: `backend/app/forecasting/baseline.py`
- Create: `backend/app/forecasting/simulation.py`
- Create: `backend/app/forecasting/backtest.py`
- Create: `backend/app/services/forecasting.py`
- Create: `backend/app/api/forecasts.py`
- Create: `backend/tests/forecasting/test_baseline.py`
- Create: `backend/tests/forecasting/test_simulation.py`
- Create: `backend/tests/forecasting/test_backtest.py`

**Interfaces:**
- Produces: `Forecaster.fit(history, context) -> ModelArtifact`.
- Produces: `Forecaster.predict(assets, event_context, artifact) -> ForecastSet`.
- Produces: `GET /api/forecasts/next?strategy=balanced`.

- [ ] **Step 1: Write deterministic forecast tests**

Create three-round history fixtures and assert rolling weights, reliability penalty, expected score, interval ordering and explanation factors. Run the same seed twice and assert identical simulations.

- [ ] **Step 2: Verify failure**

Run: `cd backend; python -m pytest tests/forecasting -v`

- [ ] **Step 3: Implement the baseline model**

Model scoring components separately using configured weights for rolling-three form, season baseline, volatility, reliability, teammate delta and event context. `Forecast` contains `expected`, `median`, `p10`, `p90`, `negative_probability`, `upside_probability` and ranked explanations.

- [ ] **Step 4: Implement leakage-safe rolling backtest**

For event `n`, build features only from events `< n`. Return MAE, bias and interval coverage. Reject a split where any input snapshot timestamp is later than the target lock time.

- [ ] **Step 5: Run tests and commit**

Run: `cd backend; python -m pytest tests/forecasting -v`

Run: `git add backend/app/forecasting backend/app/services/forecasting.py backend/app/api/forecasts.py backend/tests/forecasting; git commit -m "feat: add explainable race forecasts"`

### Task 2: Price direction and lineup optimizer

**Files:**
- Create: `backend/app/forecasting/pricing.py`
- Create: `backend/app/optimization/__init__.py`
- Create: `backend/app/optimization/models.py`
- Create: `backend/app/optimization/validator.py`
- Create: `backend/app/optimization/search.py`
- Create: `backend/app/services/recommendations.py`
- Create: `backend/app/api/recommendations.py`
- Create: `backend/tests/forecasting/test_pricing.py`
- Create: `backend/tests/optimization/test_validator.py`
- Create: `backend/tests/optimization/test_search.py`

**Interfaces:**
- Produces: `predict_price_direction(history, performance) -> PriceDirectionForecast`.
- Produces: `validate_lineup(lineup, constraints) -> LegalityReport`.
- Produces: `optimize(forecasts, constraints, current_team=None) -> RecommendationSet`.
- Produces: `POST /api/recommendations/optimize`.

- [ ] **Step 1: Write price probability tests**

Assert probabilities sum to one, insufficient history lowers confidence, and stronger recent performance cannot reduce the upward probability when all other inputs are equal.

- [ ] **Step 2: Write lineup legality tests**

Test exactly 5 unique drivers, 2 unique constructors, budget at or below 1000 tenths, locked/excluded conflicts and asset availability.

- [ ] **Step 3: Write optimizer tests**

Use a six-driver/three-constructor fixture with one provably optimal lineup. Assert stable, balanced and aggressive objectives select the expected combinations and every result passes `validate_lineup`.

- [ ] **Step 4: Implement bounded search**

Enumerate constructor pairs and use pruned driver combinations. Objective is expected score plus strategy-specific upside weight minus volatility and negative-risk penalties. Return the top three distinct legal lineups with explanations.

- [ ] **Step 5: Run tests and commit**

Run: `cd backend; python -m pytest tests/forecasting/test_pricing.py tests/optimization -v`

Run: `git add backend/app/forecasting/pricing.py backend/app/optimization backend/app/services/recommendations.py backend/app/api/recommendations.py backend/tests/forecasting/test_pricing.py backend/tests/optimization; git commit -m "feat: optimize legal Fantasy lineups"`

### Task 3: Local personal teams and transfer advice

**Files:**
- Modify: `backend/app/persistence/models.py`
- Create: `backend/alembic/versions/0002_personal_teams.py`
- Create: `backend/app/domain/personal_teams.py`
- Create: `backend/app/services/personal_teams.py`
- Create: `backend/app/api/personal_teams.py`
- Create: `backend/tests/services/test_personal_teams.py`
- Create: `backend/tests/api/test_personal_teams.py`

**Interfaces:**
- Produces: CRUD endpoints at `/api/personal-teams`.
- Produces: `recommend_changes(team, forecasts, constraints) -> TransferAdvice`.

- [ ] **Step 1: Write CRUD and validation tests**

Reject duplicate assets, illegal counts, invalid budget and more than three teams. Verify valid teams round-trip with stable asset IDs.

- [ ] **Step 2: Write transfer comparison tests**

Test keep, two-free-transfer, one-extra-transfer and no-benefit cases. For an extra transfer with raw improvement of 13 and uncertainty buffer of 4, assert the recommendation remains the free-transfer option because net conservative improvement is negative.

- [ ] **Step 3: Implement local persistence and advice**

Store team name, remaining budget, active chip state and asset links. Compare candidate lineups after transfer penalties and uncertainty buffer. Return explicit outgoing/incoming assets, budget delta, point delta and reason.

- [ ] **Step 4: Run migration and tests**

Run: `cd backend; python -m alembic upgrade head; python -m pytest tests/services/test_personal_teams.py tests/api/test_personal_teams.py -v`

- [ ] **Step 5: Commit**

Run: `git add backend/alembic/versions/0002_personal_teams.py backend/app/domain/personal_teams.py backend/app/persistence/models.py backend/app/services/personal_teams.py backend/app/api/personal_teams.py backend/tests/services/test_personal_teams.py backend/tests/api/test_personal_teams.py; git commit -m "feat: add local team transfer advice"`

### Task 4: Forecast, optimizer, and personal-team UI

**Files:**
- Modify: `frontend/src/api/types.ts`
- Modify: `frontend/src/api/queries.ts`
- Create: `frontend/src/components/ForecastInterval.tsx`
- Create: `frontend/src/components/LineupCard.tsx`
- Create: `frontend/src/components/ExplanationList.tsx`
- Create: `frontend/src/pages/ForecastPage.tsx`
- Create: `frontend/src/pages/MyTeamsPage.tsx`
- Create: `frontend/src/pages/ForecastPage.test.tsx`
- Create: `frontend/src/pages/MyTeamsPage.test.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: forecast, optimization, and personal-team APIs.
- Produces: `/forecast` and `/my-teams` routes.

- [ ] **Step 1: Write forecast-page tests**

Assert strategy switching, locked/excluded assets, legal lineup display, expected range, price direction, risk label and explanation rendering.

- [ ] **Step 2: Write personal-team tests**

Create a team by selecting 5 drivers and 2 constructors, save it, and assert transfer advice shows outgoing/incoming assets, net score change and transfer penalty.

- [ ] **Step 3: Implement typed UI**

Forms validate locally and display backend constraint errors. Recommendations never show a lineup without budget, expected score, interval and timestamp. Chip advice includes a short reason and remains advisory.

- [ ] **Step 4: Run tests and build**

Run: `cd frontend; npm test -- --run; npm run build`

- [ ] **Step 5: Commit**

Run: `git add frontend; git commit -m "feat: add forecasts and personal team advice"`

### Task 5: Current-season backfill and initial Hungarian recommendation

**Files:**
- Create: `backend/app/seed/2026_events.json`
- Create: `backend/app/seed/2026_results.json`
- Create: `backend/app/seed/2026_backfill_manifest.json`
- Create: `backend/app/seed/import_2026.py`
- Create: `backend/tests/seed/test_2026_backfill.py`
- Create: `docs/data/2026-sources.md`

**Interfaces:**
- Produces: a source-audited 2026 event/result history and initial Round 11 forecasts.

- [ ] **Step 1: Write manifest validation tests**

Assert each imported event has a source URL, fetched date, confidence, actual classifications and no duplicate event number. Assert Fantasy values without an official historical snapshot are marked `estimated` or `third_party`, never `official`.

- [ ] **Step 2: Import official event and result records**

Use Formula 1 result pages as the primary source. Preserve the Round 11 official Fantasy asset snapshot. Historical Fantasy points/prices are included only where a cited historical source supports them.

- [ ] **Step 3: Generate forecasts and recommendations**

Run a deterministic seed and persist stable, balanced and aggressive Round 11 recommendations with model/input versions and low-confidence flags where history is incomplete.

- [ ] **Step 4: Run data validation and commit**

Run: `cd backend; python -m pytest tests/seed/test_2026_backfill.py -v; python -m app.seed.import_2026 --validate`

Run: `git add backend/app/seed backend/tests/seed/test_2026_backfill.py docs/data/2026-sources.md; git commit -m "data: add audited 2026 season baseline"`

### Task 6: Full verification and visual QA

**Files:**
- Create: `e2e/intelligence.spec.ts`
- Modify: `README.md`

**Interfaces:**
- Produces: verified end-to-end recommendation and personal-team flows.

- [ ] **Step 1: Write the end-to-end flow**

Open `/forecast`, switch strategies, lock one driver, regenerate a legal lineup, create a personal team, request transfer advice, and verify the advice includes net gain and transfer penalty. Open a forecast explanation and verify source time and confidence are visible.

- [ ] **Step 2: Run all automated gates**

Run: `cd backend; python -m pytest -v --cov=app --cov-report=term-missing; python -m ruff check app tests`

Run: `cd frontend; npm test -- --run; npm run build`

Run: `cd e2e; npm test`

Expected: all tests pass.

- [ ] **Step 3: Perform browser QA**

Inspect overview, asset detail, comparison, forecast and personal-team pages at desktop and narrow widths. Confirm charts render, forms are usable, recommendations are legal, stale states are visible and no page has horizontal overflow.

- [ ] **Step 4: Verify one-command startup**

Run: `powershell -ExecutionPolicy Bypass -File scripts/start.ps1`

Expected: both services start, the browser opens, health status is visible and shutdown leaves no child processes.

- [ ] **Step 5: Commit**

Run: `git add README.md e2e; git commit -m "test: verify recommendation workflows"`

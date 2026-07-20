# F1 Fantasy Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a locally runnable application that stores versioned F1 Fantasy rules and current-season asset snapshots, exposes trend APIs, and renders overview, asset, comparison, and rules pages.

**Architecture:** A FastAPI service owns data ingestion, scoring, analytics, and SQLite persistence behind explicit interfaces. A React/TypeScript client consumes typed JSON APIs and never embeds scraping or scoring logic.

**Tech Stack:** Python 3.9+, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, pytest, React 19, TypeScript, Vite, TanStack Query, React Router, ECharts, Vitest, Testing Library, Playwright.

## Global Constraints

- Bind the service to `127.0.0.1` by default.
- Store money as integer tenths of one million dollars.
- Version rules by season and rule version.
- Keep raw source snapshots separate from normalized records.
- Never overwrite a complete snapshot with an incomplete batch.
- Do not copy Formula 1 logos, driver photography, or official page styling.
- Keep backend domain services independent from FastAPI request objects and frontend code.
- Keep frontend pages dependent on a typed API client rather than endpoint strings.

---

### Task 1: Repository scaffold and local health check

**Files:**
- Create: `.gitignore`
- Create: `README.md`
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/test_health.py`
- Create: `frontend/package.json`
- Create: `frontend/index.html`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/test/setup.ts`
- Create: `frontend/src/App.test.tsx`
- Create: `scripts/start.ps1`

**Interfaces:**
- Produces: `create_app() -> FastAPI`, `GET /api/health -> {"status": "ok"}`.
- Produces: a Vite application proxied to `http://127.0.0.1:8000`.

- [ ] **Step 1: Write the backend health test**

```python
from fastapi.testclient import TestClient

from app.main import create_app


def test_health() -> None:
    response = TestClient(create_app()).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Run the test and verify the missing module failure**

Run: `cd backend; python -m pytest tests/test_health.py -v`

Expected: collection fails because `app.main` does not exist.

- [ ] **Step 3: Implement the backend scaffold**

```python
from fastapi import FastAPI


def create_app() -> FastAPI:
    app = FastAPI(title="F1 Fantasy Helper")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
```

Configure `pyproject.toml` with FastAPI, uvicorn, Pydantic, SQLAlchemy, Alembic, httpx, BeautifulSoup, pytest, pytest-cov and Ruff. Set `requires-python = ">=3.9"`.

- [ ] **Step 4: Write and run the frontend shell test**

```tsx
import { render, screen } from "@testing-library/react";
import { App } from "./App";

it("shows the application title", () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: "F1 Fantasy Helper" })).toBeInTheDocument();
});
```

Run: `cd frontend; npm test -- --run`

Expected before implementation: FAIL because `App` is missing. Expected after implementation: PASS.

- [ ] **Step 5: Add a one-command launcher**

`scripts/start.ps1` starts uvicorn and Vite in separate hidden processes, waits for both ports, opens `http://127.0.0.1:5173`, and stops child processes when the script exits. It must resolve all paths relative to `$PSScriptRoot`.

- [ ] **Step 6: Verify both applications**

Run: `cd backend; python -m pytest -v`

Run: `cd frontend; npm test -- --run; npm run build`

Expected: all tests pass and Vite produces `dist/`.

- [ ] **Step 7: Commit**

Run: `git add .gitignore README.md backend frontend scripts; git commit -m "chore: scaffold local F1 Fantasy app"`

### Task 2: Versioned rules and scoring breakdowns

**Files:**
- Create: `backend/app/domain/__init__.py`
- Create: `backend/app/domain/enums.py`
- Create: `backend/app/domain/scoring.py`
- Create: `backend/app/rules/__init__.py`
- Create: `backend/app/rules/models.py`
- Create: `backend/app/rules/provider.py`
- Create: `backend/app/rules/season_2026.json`
- Create: `backend/tests/rules/test_scoring.py`
- Create: `backend/tests/rules/test_provider.py`

**Interfaces:**
- Produces: `RuleProvider.get_rules(season: int, version: str | None = None) -> RuleSet`.
- Produces: `score_driver(input: DriverWeekendInput, rules: RuleSet) -> ScoreBreakdown`.
- Produces: `score_constructor(input: ConstructorWeekendInput, rules: RuleSet) -> ScoreBreakdown`.

- [ ] **Step 1: Write failing driver-scoring tests**

Cover qualifying position, qualifying NC, Sprint positions gained/lost cap, fastest lap, race result, overtakes, DOTD, DNF and DSQ. Use a concrete example asserting both category values and total:

```python
def test_scores_complete_race_weekend(rule_set: RuleSet) -> None:
    result = score_driver(
        DriverWeekendInput(
            qualifying_position=3,
            sprint_start=None,
            sprint_finish=None,
            race_start=7,
            race_finish=3,
            race_overtakes=3,
            race_fastest_lap=True,
            driver_of_the_day=True,
            race_classified=True,
        ),
        rule_set,
    )
    assert result.categories == {
        "qualifying_result": 8,
        "race_positions_gained": 4,
        "race_overtakes": 3,
        "race_fastest_lap": 10,
        "driver_of_the_day": 10,
        "race_result": 15,
    }
    assert result.total == 50
```

- [ ] **Step 2: Run the scoring tests**

Run: `cd backend; python -m pytest tests/rules/test_scoring.py -v`

Expected: FAIL because scoring types and functions do not exist.

- [ ] **Step 3: Implement immutable rules and scoring functions**

Use Pydantic frozen models for rule tables and dataclasses for calculation inputs. Return a `ScoreBreakdown` with an ordered category map and computed total. Constructor scoring reuses driver category results but excludes DOTD and adds qualifying-stage and pit-stop categories.

- [ ] **Step 4: Test the provider and source metadata**

```python
def test_loads_2026_rules() -> None:
    rules = RuleProvider().get_rules(2026)
    assert rules.team.driver_count == 5
    assert rules.team.constructor_count == 2
    assert rules.team.budget_tenths == 1000
    assert rules.transfers.extra_transfer_penalty == -10
    assert rules.pricing.minimum_tenths == 30
    assert rules.pricing.maximum_tenths == 340
```

- [ ] **Step 5: Run all rule tests and commit**

Run: `cd backend; python -m pytest tests/rules -v`

Expected: PASS.

Run: `git add backend/app/domain backend/app/rules backend/tests/rules; git commit -m "feat: add versioned 2026 scoring rules"`

### Task 3: SQLite persistence and deterministic current snapshot seed

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/versions/0001_initial.py`
- Create: `backend/app/db.py`
- Create: `backend/app/persistence/models.py`
- Create: `backend/app/persistence/repositories.py`
- Create: `backend/app/domain/assets.py`
- Create: `backend/app/seed/2026_round_11.json`
- Create: `backend/app/seed/load_seed.py`
- Create: `backend/tests/persistence/test_repositories.py`
- Create: `backend/tests/seed/test_seed.py`

**Interfaces:**
- Produces: `AssetRepository.list_assets(season: int, kind: AssetKind | None) -> list[Asset]`.
- Produces: `SnapshotRepository.save_validated(batch: NormalizedBatch) -> SnapshotSummary`.
- Produces: `load_seed(session: Session, path: Path) -> SnapshotSummary`.

- [ ] **Step 1: Write failing repository tests**

Test integer price storage, unique source hash, idempotent import, rollback on incomplete batches, and driver/constructor list queries.

```python
def test_seed_import_is_idempotent(session: Session, seed_path: Path) -> None:
    first = load_seed(session, seed_path)
    second = load_seed(session, seed_path)
    assert first.snapshot_id == second.snapshot_id
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 33
```

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend; python -m pytest tests/persistence tests/seed -v`

Expected: FAIL because persistence modules are absent.

- [ ] **Step 3: Implement schema and repositories**

Create tables for seasons, events, assets, source snapshots, asset snapshots, session results, score breakdowns and derived metrics. Use a `content_hash` unique constraint and one transaction per normalized batch.

- [ ] **Step 4: Add the verified Round 11 public snapshot**

The seed contains 22 drivers and 11 constructors with `price_tenths`, `season_points`, `selection_percent`, `round_change_tenths`, source URL, fetched timestamp and confidence. Data is copied from the official public Create Team page observed on 2026-07-20.

- [ ] **Step 5: Run migration and seed tests**

Run: `cd backend; python -m alembic upgrade head; python -m pytest tests/persistence tests/seed -v`

Expected: PASS with 33 normalized asset snapshot records.

- [ ] **Step 6: Commit**

Run: `git add backend/alembic* backend/app/db.py backend/app/persistence backend/app/domain/assets.py backend/app/seed backend/tests/persistence backend/tests/seed; git commit -m "feat: persist versioned asset snapshots"`

### Task 4: Source adapters and refresh orchestration

**Files:**
- Create: `backend/app/sources/__init__.py`
- Create: `backend/app/sources/base.py`
- Create: `backend/app/sources/fantasy_public.py`
- Create: `backend/app/sources/formula1_results.py`
- Create: `backend/app/sources/manual_json.py`
- Create: `backend/app/services/ingestion.py`
- Create: `backend/app/api/ingestion.py`
- Create: `backend/tests/fixtures/fantasy_create_team.html`
- Create: `backend/tests/sources/test_fantasy_public.py`
- Create: `backend/tests/services/test_ingestion.py`

**Interfaces:**
- Produces: `SourceAdapter.fetch(context) -> RawSnapshot`.
- Produces: `SourceAdapter.parse(snapshot) -> NormalizedBatch`.
- Produces: `SourceAdapter.validate(batch) -> ValidationReport`.
- Produces: `IngestionService.refresh(request: RefreshRequest) -> RefreshResult`.

- [ ] **Step 1: Write parser contract tests**

```python
def test_parses_complete_asset_page(adapter: FantasyPublicAdapter, html: str) -> None:
    batch = adapter.parse(RawSnapshot.from_text(html, source_url="fixture://create-team"))
    report = adapter.validate(batch)
    assert report.is_complete
    assert len(batch.drivers) == 22
    assert len(batch.constructors) == 11
    assert batch.asset_by_name("Kimi Antonelli").price_tenths == 256
```

- [ ] **Step 2: Run parser tests and verify failure**

Run: `cd backend; python -m pytest tests/sources/test_fantasy_public.py -v`

Expected: FAIL because adapters are absent.

- [ ] **Step 3: Implement adapters and validation**

Parse semantic text labels rather than positional child indices. Validate expected counts, unique names, bounded prices and numeric fields. `ManualJsonAdapter` uses the same normalized models and validation.

- [ ] **Step 4: Implement refresh safety tests**

Test that a failed fetch leaves existing data untouched, an incomplete parse is recorded but not normalized, and a repeated complete snapshot is idempotent.

- [ ] **Step 5: Implement the refresh endpoint and commit**

`POST /api/ingestion/refresh` accepts only a fixed source enum and optional local file path confined to the project import directory. It never accepts arbitrary URLs.

Run: `cd backend; python -m pytest tests/sources tests/services -v`

Run: `git add backend/app/sources backend/app/services/ingestion.py backend/app/api/ingestion.py backend/tests/fixtures backend/tests/sources backend/tests/services; git commit -m "feat: add validated data refresh pipeline"`

### Task 5: Analytics and public APIs

**Files:**
- Create: `backend/app/analytics/__init__.py`
- Create: `backend/app/analytics/metrics.py`
- Create: `backend/app/services/assets.py`
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/meta.py`
- Create: `backend/app/api/rules.py`
- Create: `backend/app/api/events.py`
- Create: `backend/app/api/assets.py`
- Create: `backend/app/api/schemas.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/analytics/test_metrics.py`
- Create: `backend/tests/api/test_assets.py`

**Interfaces:**
- Produces: `compute_asset_metrics(history: list[AssetSnapshotValue]) -> AssetMetrics`.
- Produces: `GET /api/meta/status`, `/api/rules/{season}`, `/api/events`, `/api/assets`, `/api/assets/{asset_id}`.

- [ ] **Step 1: Write rolling metric tests**

Test latest value, round delta, rolling-three mean, standard deviation, points per million and insufficient-history status with exact expected values.

- [ ] **Step 2: Run tests and verify failure**

Run: `cd backend; python -m pytest tests/analytics/test_metrics.py -v`

- [ ] **Step 3: Implement pure metric functions**

Metric functions accept domain values and return immutable result models; they do not query the database.

- [ ] **Step 4: Write API tests**

```python
def test_assets_endpoint_returns_source_metadata(client: TestClient) -> None:
    response = client.get("/api/assets?season=2026&kind=driver")
    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 22
    assert body["source"]["url"].startswith("https://fantasy.formula1.com/")
    assert body["source"]["is_stale"] is False
```

- [ ] **Step 5: Implement API schemas and routes**

Return camelCase JSON fields through explicit Pydantic aliases. Include `source`, `fetchedAt`, `confidence`, `parserVersion` and `isStale` in all data collections.

- [ ] **Step 6: Run backend suite and commit**

Run: `cd backend; python -m pytest -v --cov=app --cov-report=term-missing`

Run: `git add backend/app/analytics backend/app/services/assets.py backend/app/api backend/app/main.py backend/tests/analytics backend/tests/api; git commit -m "feat: expose asset trends and source status"`

### Task 6: Typed frontend shell, overview, assets, comparison, and rules

**Files:**
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/types.ts`
- Create: `frontend/src/api/queries.ts`
- Create: `frontend/src/layout/AppShell.tsx`
- Create: `frontend/src/components/DataFreshness.tsx`
- Create: `frontend/src/components/MetricCard.tsx`
- Create: `frontend/src/components/TrendChart.tsx`
- Create: `frontend/src/pages/OverviewPage.tsx`
- Create: `frontend/src/pages/AssetsPage.tsx`
- Create: `frontend/src/pages/AssetDetailPage.tsx`
- Create: `frontend/src/pages/ComparisonPage.tsx`
- Create: `frontend/src/pages/RulesPage.tsx`
- Create: `frontend/src/styles/tokens.css`
- Create: `frontend/src/styles/global.css`
- Modify: `frontend/src/App.tsx`
- Create: `frontend/src/pages/OverviewPage.test.tsx`
- Create: `frontend/src/pages/ComparisonPage.test.tsx`

**Interfaces:**
- Consumes: foundation API endpoints from Task 5.
- Produces: routes `/`, `/assets`, `/assets/:assetId`, `/compare`, `/rules`.

- [ ] **Step 1: Write page tests with mocked API responses**

```tsx
it("shows stale data prominently", async () => {
  server.use(http.get("/api/meta/status", () => HttpResponse.json(staleStatus)));
  render(<OverviewPage />);
  expect(await screen.findByText("数据已过期")).toBeVisible();
});
```

Comparison tests select two assets and assert the legend includes both names and that points/price modes can be toggled.

- [ ] **Step 2: Run tests and verify failure**

Run: `cd frontend; npm test -- --run`

Expected: FAIL because pages and query providers are absent.

- [ ] **Step 3: Implement the typed API client and query hooks**

`request<T>(path, init)` throws a normalized `ApiError` containing `code`, `message`, `retryable` and optional `staleDataAvailable`. Endpoint paths exist only in `queries.ts`.

- [ ] **Step 4: Implement the application shell and pages**

Use a dark, original data-dashboard design. ECharts options are built by pure functions. All pages support loading, empty, stale and error states. Do not use official images.

- [ ] **Step 5: Run frontend tests and build**

Run: `cd frontend; npm test -- --run; npm run build`

Expected: PASS and a production bundle without TypeScript errors.

- [ ] **Step 6: Commit**

Run: `git add frontend; git commit -m "feat: add season and asset trend dashboard"`

### Task 7: Foundation end-to-end verification

**Files:**
- Create: `e2e/package.json`
- Create: `e2e/playwright.config.ts`
- Create: `e2e/foundation.spec.ts`
- Modify: `README.md`

**Interfaces:**
- Consumes: complete foundation backend and frontend.
- Produces: verified local user flow and documented startup.

- [ ] **Step 1: Write the failing browser flow**

The test starts both services, opens the overview, checks Round 11 and the Hungarian Grand Prix, navigates to Kimi Antonelli, verifies current price 25.6M, compares Kimi Antonelli with Lewis Hamilton, and opens the 2026 rules page.

- [ ] **Step 2: Run the end-to-end test**

Run: `cd e2e; npm test`

Expected before final fixes: FAIL at the first missing or inaccessible behavior.

- [ ] **Step 3: Fix only demonstrated integration gaps**

Use the failing locator or API response as evidence. Keep fixes within the owning module and add a regression unit test when the failure is not already covered.

- [ ] **Step 4: Run all quality gates**

Run: `cd backend; python -m pytest -v --cov=app --cov-report=term-missing; python -m ruff check app tests`

Run: `cd frontend; npm test -- --run; npm run build`

Run: `cd e2e; npm test`

Expected: all commands pass.

- [ ] **Step 5: Inspect the application visually**

Open desktop width and narrow width in a real browser. Verify there is no clipped navigation, unreadable chart, horizontal page overflow, hidden stale-data notice or low-contrast text.

- [ ] **Step 6: Commit**

Run: `git add README.md e2e backend frontend scripts; git commit -m "test: verify foundation user journey"`


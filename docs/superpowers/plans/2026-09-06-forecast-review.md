# Forecast Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 2026 赛季提供可立即查看的逐站模型回测，并从 Round 13 起保存和复盘用户真实生成的推荐阵容。

**Architecture:** 推荐持久化通过独立 SQLAlchemy 模型与仓储挂接到现有 `forecast_runs`；回测逐轮详情作为可重建 JSON 缓存保存在 `backtest_summaries`。新的查询服务统一读取两类证据，但 API 与 UI 必须分别标记“历史回测”和“真实保存”，绝不合并统计。

**Tech Stack:** Python 3.12、FastAPI、Pydantic v2、SQLAlchemy 2、Alembic、SQLite、React 19、TypeScript、TanStack Query、Vitest、Playwright。

**Spec:** `docs/superpowers/specs/2026-09-06-forecast-review-design.md`

## Global Constraints

- 历史重算只能称为“锁定前数据回测”，不能称为真实保存的推荐。
- 真实推荐只来自用户点击优化接口后持久化的记录。
- 阵容实际分只计算 5 位车手和 2 支车队的普通原始分，不计 Boost、Chip 或转会罚分。
- 所有写入必须幂等并通过独立合法性复核；失败时回滚本次推荐写入。
- 锁定后不得生成或保存新推荐，读取历史不受影响。
- FastAPI 路由只做参数校验、状态码和响应映射。
- 不读取账号、Cookie 或官方已提交阵容，不伪造 Round 1–12 历史推荐。

---

### Task 1: Recommendation persistence schema

**Files:**
- Create: `backend/alembic/versions/0008_forecast_review_details.py`
- Create: `backend/app/persistence/recommendation_models.py`
- Modify: `backend/app/persistence/models.py`
- Modify: `backend/app/persistence/backtest_models.py`
- Test: `backend/tests/persistence/test_recommendation_models.py`

**Interfaces:**
- Consumes: `ForecastRunRecord.id`, `AssetRecord.id`, existing `Base` and SQLite-compatible `PRIMARY_KEY` pattern.
- Produces: `RecommendationRunRecord`, `RecommendationLineupRecord`, `RecommendationLineupAssetRecord`, and `BacktestSummaryRecord.round_details_json: str`.

- [ ] **Step 1: Write the failing metadata test**

```python
from sqlalchemy import UniqueConstraint


def _unique_sets(table) -> list[set[str]]:
    return [
        set(constraint.columns.keys())
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    ]


def test_recommendation_schema_has_idempotency_and_slot_constraints() -> None:
    run = RecommendationRunRecord.__table__
    lineup = RecommendationLineupRecord.__table__
    asset = RecommendationLineupAssetRecord.__table__
    assert {"forecast_run_id", "budget_tenths", "constraints_fingerprint"} in _unique_sets(run)
    assert {"recommendation_run_id", "rank"} in _unique_sets(lineup)
    assert {"lineup_id", "asset_kind", "slot_index"} in _unique_sets(asset)


def test_backtest_summary_has_round_details_cache() -> None:
    assert "round_details_json" in BacktestSummaryRecord.__table__.columns
```

- [ ] **Step 2: Run the test and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/persistence/test_recommendation_models.py -q`

Expected: collection fails because `app.persistence.recommendation_models` and `round_details_json` do not exist.

- [ ] **Step 3: Add focused SQLAlchemy models**

Implement three records with the exact fields from the spec. Use `Text` for JSON, `Numeric(12, 4)` for prediction values, `Boolean` for legality, and foreign keys with `ondelete="RESTRICT"` except lineup children, which use `CASCADE`. Add non-negative checks for price and cost, and probability-free numeric fields only.

Register the new module beside the existing late imports in `app/persistence/models.py`:

```python
from app.persistence import recommendation_models as _recommendation_models  # noqa: E402, F401
```

Add to `BacktestSummaryRecord`:

```python
round_details_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
```

- [ ] **Step 4: Add Alembic revision `0008_forecast_review_details`**

The migration must create the three tables and indexes, then add `round_details_json` with `server_default="[]"`. Downgrade drops recommendation child tables before the parent and removes the cache column. Use batch alteration for SQLite compatibility.

- [ ] **Step 5: Verify GREEN and migration reversibility**

Run:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest tests/persistence/test_recommendation_models.py -q
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\alembic.exe downgrade 0007_season_run_orchestration
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\alembic.exe check
```

Expected: tests pass, all three migration operations succeed, and Alembic reports no new upgrade operations.

- [ ] **Step 6: Commit**

```powershell
git add backend/alembic/versions/0008_forecast_review_details.py backend/app/persistence/models.py backend/app/persistence/backtest_models.py backend/app/persistence/recommendation_models.py backend/tests/persistence/test_recommendation_models.py
git commit -m "feat: add recommendation review persistence"
```

---

### Task 2: Idempotent recommendation repository and locked-write guard

**Files:**
- Create: `backend/app/persistence/recommendation_repositories.py`
- Create: `backend/tests/persistence/test_recommendation_repositories.py`
- Modify: `backend/app/services/recommendations.py`
- Modify: `backend/app/api/recommendation_schemas.py`
- Modify: `backend/app/api/recommendations.py`
- Modify: `backend/tests/api/test_recommendations.py`

**Interfaces:**
- Consumes: `ForecastRepository.save(forecast) -> ForecastSaveSummary`, `validate_lineup(lineup, candidates, constraints) -> LegalityReport`, `LineupConstraints`, `RecommendationSet`.
- Produces: `RecommendationSaveSummary(run_id: int, reused: bool)`, `RecommendationLockedError`, and response fields `recommendation_run_id` / `reused`.

- [ ] **Step 1: Write repository behavior tests**

Cover these independent behaviors with real in-memory SQLite:

```python
def test_save_same_forecast_and_constraints_reuses_recommendation(session: Session) -> None:
    first = repository.save(forecast_run_id, constraints, recommendation)
    second = repository.save(forecast_run_id, constraints, recommendation)
    assert second.run_id == first.run_id
    assert second.reused is True
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 1


def test_save_different_constraints_creates_another_recommendation(session: Session) -> None:
    first = repository.save(forecast_run_id, base_constraints, recommendation)
    second = repository.save(forecast_run_id, changed_constraints, recommendation)
    assert second.run_id != first.run_id


def test_save_rejects_lineup_that_fails_independent_validation(session: Session) -> None:
    with pytest.raises(ValueError, match="recommendation lineup must be legal"):
        repository.save(forecast_run_id, constraints, illegal_recommendation)
    assert session.scalar(select(func.count(RecommendationRunRecord.id))) == 0
```

- [ ] **Step 2: Run repository tests and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/persistence/test_recommendation_repositories.py -q`

Expected: import fails because the repository is missing.

- [ ] **Step 3: Implement repository**

Create a stable SHA-256 fingerprint from sorted locked/excluded IDs. Serialize JSON with sorted keys and compact separators. `save()` must:

1. Reject any `legality_verified=False` lineup before inserting.
2. Find existing run by forecast run, budget and fingerprint.
3. Insert parent, ranked lineups, and ordered driver/constructor assets in one transaction.
4. Roll back on any exception.

Return:

```python
@dataclass(frozen=True, kw_only=True)
class RecommendationSaveSummary:
    run_id: int
    reused: bool
```

- [ ] **Step 4: Verify repository GREEN**

Run the repository test file again. Expected: all tests pass.

- [ ] **Step 5: Write failing service and API tests**

Extend `test_recommendations.py` to assert successful responses include a stable positive `recommendationRunId`, repeated identical calls return `reused=true`, and a clock after `lockAt` returns 409 without rows:

```python
assert first.json()["recommendationRunId"] == second.json()["recommendationRunId"]
assert second.json()["reused"] is True
assert locked_response.status_code == 409
assert count_recommendations(factory) == 0
```

- [ ] **Step 6: Run API tests and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/api/test_recommendations.py -q`

Expected: response fields are absent and locked request returns the existing success status.

- [ ] **Step 7: Integrate persistence and lock handling**

Keep optimization computation in `RecommendationService`. Inject the session into that service, reject `forecast.is_locked` with `RecommendationLockedError`, save/reuse the forecast through `ForecastRepository`, save/reuse the recommendation through `RecommendationRepository`, and add the two persistence fields to `RecommendationSet`.

Map only `RecommendationLockedError` to HTTP 409 in the router. Do not return exception text for other internal errors.

- [ ] **Step 8: Verify GREEN and commit**

Run:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest tests/persistence/test_recommendation_repositories.py tests/api/test_recommendations.py -q
..\.venv\Scripts\python.exe -m ruff check app tests
```

Commit:

```powershell
git add backend/app/persistence/recommendation_repositories.py backend/app/services/recommendations.py backend/app/api/recommendation_schemas.py backend/app/api/recommendations.py backend/tests/persistence/test_recommendation_repositories.py backend/tests/api/test_recommendations.py
git commit -m "feat: persist generated recommendations"
```

---

### Task 3: Price-aware per-round backtest details

**Files:**
- Modify: `backend/app/forecasting/backtest.py`
- Modify: `backend/app/services/backtest_cases.py`
- Modify: `backend/app/services/backtesting.py`
- Modify: `backend/app/persistence/backtest_summary_repositories.py`
- Modify: `backend/app/api/forecast_schemas.py`
- Modify: `backend/tests/forecasting/test_backtest.py`
- Modify: `backend/tests/services/test_backtesting.py`
- Modify: `backend/tests/persistence/test_backtest_summary_repositories.py`

**Interfaces:**
- Produces: `BacktestPriceResult(predicted_direction, actual_direction, correct)`, `BacktestRoundDetail`, and `BacktestReport.round_details`.
- Preserves: the existing summary response fields and cache-hit behavior under 500 ms.

- [ ] **Step 1: Write failing pure backtest tests**

Create cases whose history implies upward, flat and downward predictions and whose target snapshot has known `round_change_tenths`. Assert the returned prediction contains actual and predicted direction, while a missing actual price change yields `price_correct=None`.

Also assert a round aggregate computes:

```python
assert detail.target_round == 12
assert detail.observation_count == 2
assert detail.mae == 3.0
assert detail.price_direction_accuracy == 0.5
assert detail.top_misses[0].absolute_error >= detail.top_misses[1].absolute_error
```

- [ ] **Step 2: Run pure tests and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/forecasting/test_backtest.py -q`

Expected: `BacktestPrediction` lacks the price fields and round aggregation API.

- [ ] **Step 3: Implement price evaluation and aggregation**

Add `actual_price_change_tenths: int | None` to `BacktestCase`. During `_predict`, call `predict_price_direction(case.asset.price_changes_tenths, momentum)` using the same momentum helper as production forecasting; expose or relocate that helper only if both callers have identical intent. Determine predicted direction by the largest probability with deterministic tie order `stay`, `up`, `down`; actual direction is the sign of target price change.

Create a pure `summarize_rounds(predictions, asset_lookup)` function returning round details. Limit `top_misses` to 5 assets per round.

- [ ] **Step 4: Extend case builder with actual price changes**

Change `_actuals()` to return both `round_points` and `round_change_tenths` from the latest final snapshot. Retain the existing lock-time input filter unchanged.

- [ ] **Step 5: Write failing cache tests**

Assert that the first request stores serialized round details, a second cache hit returns identical details without invoking `_cases()`, and an existing row with `round_details_json="[]"` triggers one recomputation rather than returning incomplete data.

- [ ] **Step 6: Run cache tests and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/services/test_backtesting.py tests/persistence/test_backtest_summary_repositories.py -q`

Expected: persistence inputs and reports have no round-detail field.

- [ ] **Step 7: Persist and map round details**

Add `round_details_json` to `BacktestSummaryInput`, `_values`, `_updates`, `_cached_report`, and `BacktestSchema`. Use explicit DTO-to-dict mapping rather than serializing dataclasses implicitly. Treat empty details in an old cache row as a cache miss; retain `stale=true` fallback if recomputation fails.

- [ ] **Step 8: Verify performance and commit**

Run:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest tests/forecasting/test_backtest.py tests/services/test_backtesting.py tests/persistence/test_backtest_summary_repositories.py -q
..\.venv\Scripts\python.exe -m pytest tests/services/test_backtest_cache_performance.py -q
```

Expected: all pass and measured cache hit is below 500 ms.

Commit:

```powershell
git add backend/app/forecasting/backtest.py backend/app/services/backtest_cases.py backend/app/services/backtesting.py backend/app/persistence/backtest_summary_repositories.py backend/app/api/forecast_schemas.py backend/tests/forecasting/test_backtest.py backend/tests/services/test_backtesting.py backend/tests/persistence/test_backtest_summary_repositories.py
git commit -m "feat: add per-round backtest reviews"
```

---

### Task 4: Unified forecast-review query API

**Files:**
- Create: `backend/app/services/forecast_review_queries.py`
- Create: `backend/tests/services/test_forecast_review_queries.py`
- Modify: `backend/app/api/forecast_schemas.py`
- Modify: `backend/app/api/forecasts.py`
- Modify: `backend/tests/api/test_forecasts.py`

**Interfaces:**
- Consumes: cached `BacktestReport.round_details`, recommendation persistence tables, final complete asset snapshots.
- Produces: `ForecastReviewCollection(backtest_rounds, saved_recommendations, source)` and `GET /api/forecasts/reviews?strategy&limit`.

- [ ] **Step 1: Write failing service tests**

Use real SQLite data to cover separately:

```python
def test_reviews_return_waiting_saved_recommendation_before_final_snapshot(session):
    saved = seed_recommendation_review_fixture(session, with_final_snapshot=False)
    result = ForecastReviewQueryService(session, fixed_clock).get(BALANCED, limit=5)
    assert result.saved_recommendations[0].run_id == saved.run_id
    assert result.saved_recommendations[0].status == "waiting_for_results"


def test_reviews_compute_plain_actual_total_after_complete_final_snapshot(session):
    seed_recommendation_review_fixture(session, with_final_snapshot=True)
    result = ForecastReviewQueryService(session, fixed_clock).get(BALANCED, limit=5)
    lineup = result.saved_recommendations[0].lineups[0]
    assert len(lineup.assets) == 7
    assert lineup.actual_points == sum(item.actual_points for item in lineup.assets)
    assert lineup.score_basis == "plain_no_boost_chip_or_transfer_penalty"


def test_reviews_keep_multiple_real_generation_records_in_reverse_time_order(session):
    older = seed_recommendation_review_fixture(session, generated_minute=1)
    newer = seed_recommendation_review_fixture(session, generated_minute=2)
    result = ForecastReviewQueryService(session, fixed_clock).get(BALANCED, limit=5)
    assert [item.run_id for item in result.saved_recommendations] == [newer.run_id, older.run_id]


def test_reviews_do_not_fabricate_historical_recommendations(session):
    seed_backtest_history(session)
    result = ForecastReviewQueryService(session, fixed_clock).get(BALANCED, limit=5)
    assert result.backtest_rounds
    assert result.saved_recommendations == ()
```

Define `seed_recommendation_review_fixture` and `seed_backtest_history` as test-local factories in this file. They must insert only the minimum real SQLAlchemy records needed by the public query service and return a small dataclass containing the saved run ID; do not mock the query service or database.

For the completed case assert each lineup contains exactly 7 asset contributions and:

```python
assert lineup.actual_points == sum(item.actual_points for item in lineup.assets)
assert lineup.score_basis == "plain_no_boost_chip_or_transfer_penalty"
assert saved.status == "completed"
```

- [ ] **Step 2: Run service tests and verify RED**

Run: `Set-Location backend; ..\.venv\Scripts\python.exe -m pytest tests/services/test_forecast_review_queries.py -q`

Expected: query service does not exist.

- [ ] **Step 3: Implement focused query service**

Keep SQL selection and mapping in separate functions. Select recommendation runs by strategy, order by `generated_at DESC`, limit to 1–20. A round is complete only when the latest complete final source contains round points for all seven saved asset IDs. Convert SQLite-naive timestamps back to UTC at the response boundary.

Use the existing asset/source status mapper for provenance. Do not call the optimizer or regenerate predictions from this read service.

- [ ] **Step 4: Verify service GREEN**

Run the service test file again. Expected: all tests pass.

- [ ] **Step 5: Write failing API contract tests**

Assert an empty database returns 200 with both arrays empty, seeded data returns camelCase fields, and `limit=0`, `limit=21`, or invalid strategy returns 422.

- [ ] **Step 6: Add schemas and route**

Add explicit Pydantic schemas for backtest assets, round summaries, saved recommendation runs, lineups and asset contributions. Register `GET /reviews` before the parameter-free `/next` helper calls do not matter because paths are distinct. Define:

```python
limit: Annotated[int, Query(ge=1, le=20)] = 5
```

Return 200 with empty collections rather than 404.

- [ ] **Step 7: Verify API and commit**

Run:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest tests/services/test_forecast_review_queries.py tests/api/test_forecasts.py -q
..\.venv\Scripts\python.exe -m ruff check app tests
```

Commit:

```powershell
git add backend/app/services/forecast_review_queries.py backend/app/api/forecast_schemas.py backend/app/api/forecasts.py backend/tests/services/test_forecast_review_queries.py backend/tests/api/test_forecasts.py
git commit -m "feat: expose forecast decision reviews"
```

---

### Task 5: Forecast review React panel

**Files:**
- Create: `frontend/src/components/ForecastReviewPanel.tsx`
- Create: `frontend/src/components/ForecastReviewPanel.test.tsx`
- Modify: `frontend/src/api/intelligenceTypes.ts`
- Modify: `frontend/src/api/queries.ts`
- Modify: `frontend/src/pages/ForecastPage.tsx`
- Modify: `frontend/src/test/intelligenceFixtures.ts`
- Modify: `frontend/src/styles/intelligence.css`
- Modify: `frontend/src/pages/ForecastPage.test.tsx`

**Interfaces:**
- Consumes: `GET /api/forecasts/reviews`, `ForecastStrategy`, and returned `recommendationRunId` from optimization.
- Produces: `useForecastReviews(strategy, limit)`, a standalone `ForecastReviewPanel`, and automatic review-query invalidation after successful optimization.

- [ ] **Step 1: Read required frontend skills before editing**

Read completely: `react`, `typescript-best-practices`, and `tanstack-query`. Apply existing project patterns; do not add dependencies.

- [ ] **Step 2: Write failing component tests**

Test four independent states:

1. Backtest tab shows “锁定前数据回测”, round selector, metrics and top miss.
2. Real recommendation tab shows “等待赛果” and the disclaimer “未计 Boost、Chip 和转会罚分”.
3. Empty real history explains that only future user-generated recommendations are saved.
4. Failed query renders a local alert without hiding the rest of the forecast page.

Use response fixtures with one Round 12 backtest and one Round 13 saved recommendation; assert visible behavior rather than component internals.

- [ ] **Step 3: Run component tests and verify RED**

Run: `Set-Location frontend; npm test -- --run src/components/ForecastReviewPanel.test.tsx`

Expected: component and types do not exist.

- [ ] **Step 4: Add types, query hook and component**

Define discriminated saved status as `"waiting_for_results" | "completed"`. Keep the selected tab and round in local component state. Render no more than five top misses and always render the evidence label next to metrics.

Add:

```typescript
export function useForecastReviews(strategy: ForecastStrategy, limit = 5) {
  return useQuery({
    queryKey: ["forecast-reviews", season, strategy, limit],
    queryFn: () => request<ForecastReviewCollection>(
      `/api/forecasts/reviews?strategy=${strategy}&limit=${limit}`,
    ),
  });
}
```

Place the panel after `BacktestPanel` in `ForecastPage`.

- [ ] **Step 5: Invalidate real reviews after optimization**

Give `useOptimizeLineup` access to `useQueryClient()` and invalidate `['forecast-reviews', season]` on success. Preserve the existing mutation response and UI behavior.

- [ ] **Step 6: Verify GREEN and page regression**

Run:

```powershell
Set-Location frontend
npm test -- --run src/components/ForecastReviewPanel.test.tsx src/pages/ForecastPage.test.tsx
npm run typecheck
```

Expected: all tests and typecheck pass.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/components/ForecastReviewPanel.tsx frontend/src/components/ForecastReviewPanel.test.tsx frontend/src/api/intelligenceTypes.ts frontend/src/api/queries.ts frontend/src/pages/ForecastPage.tsx frontend/src/test/intelligenceFixtures.ts frontend/src/styles/intelligence.css frontend/src/pages/ForecastPage.test.tsx
git commit -m "feat: show per-round forecast reviews"
```

---

### Task 6: End-to-end acceptance, documentation, and final review

**Files:**
- Modify: `e2e/intelligence.spec.ts`
- Modify: `README.md`
- Create: `docs/USER_GUIDE.md`

**Interfaces:**
- Consumes: all prior tasks.
- Produces: browser-level proof that a generated recommendation becomes a saved waiting review, plus final user instructions.

- [ ] **Step 1: Write the failing E2E assertion**

Extend the forecast scenario:

```typescript
await page.getByRole("button", { name: "生成推荐阵容" }).click();
await expect(page.getByText("合法性已复核")).toBeVisible();
await page.getByRole("button", { name: "真实推荐" }).click();
await expect(page.getByText("等待赛果")).toBeVisible();
await expect(page.getByText(/未计 Boost、Chip 和转会罚分/)).toBeVisible();
```

- [ ] **Step 2: Run E2E and verify RED**

Run: `Set-Location e2e; npm test -- intelligence.spec.ts --workers=1`

Expected: the new real-review controls or waiting record are absent.

- [ ] **Step 3: Fix only integration defects revealed by E2E**

Do not broaden scope. If a browser/API timing issue appears, invalidate and await the exact TanStack Query rather than adding sleeps or Playwright retries.

- [ ] **Step 4: Write concise usage documentation**

`docs/USER_GUIDE.md` must include exact Windows commands for installation, startup, manual season cycle, optional Task Scheduler installation/removal, generating a recommendation, interpreting backtest versus real recommendation, waiting-for-results behavior, data/privacy boundaries, and troubleshooting.

Update README current progress and link to the guide. State that Round 1–12 have no genuine saved recommendation history.

- [ ] **Step 5: Run full verification**

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check app tests
..\.venv\Scripts\alembic.exe check
Set-Location ..\frontend
npm test -- --run
npm run typecheck
npm run build
Set-Location ..\e2e
npm test -- --workers=1
Set-Location ..
git diff --check
git status --short
```

Expected: all commands exit 0. The existing Vite chunk-size warning is acceptable only if no chunk grew materially; record it as non-blocking.

- [ ] **Step 6: Repeat the critical browser flow three times**

Run: `Set-Location e2e; 1..3 | ForEach-Object { npm test -- intelligence.spec.ts --workers=1 }`

Expected: every run passes without retry.

- [ ] **Step 7: Review the complete diff**

Inspect `git diff 5624830...HEAD`, migration downgrade order, API error mapping, evidence labels, transaction boundaries and query counts. Fix all P0/P1 findings and rerun affected tests.

- [ ] **Step 8: Commit documentation and acceptance changes**

```powershell
git add e2e/intelligence.spec.ts README.md docs/USER_GUIDE.md
git commit -m "docs: explain forecast review workflow"
```

Do not push or merge without explicit user request.

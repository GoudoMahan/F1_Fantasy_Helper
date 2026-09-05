from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import create_app
from app.persistence.models import Season
from app.persistence.season_run_models import SeasonRunRecord, SeasonRunStepRecord
from tests.api.test_season_runs import _cycle_factory, _factory


def _record(season_id: int) -> SeasonRunRecord:
    return SeasonRunRecord(
        season_id=season_id,
        status="failed",
        trigger="manual",
        started_at=datetime(2026, 9, 5, tzinfo=UTC),
        input_fingerprint="a" * 64,
    )


def test_create_rejects_existing_unsupported_season_without_starting_run() -> None:
    factory = _factory()
    with factory() as session:
        session.add(Season(year=2025))
        session.commit()
    client = TestClient(create_app(session_factory=factory, season_cycle_factory=_cycle_factory))

    response = client.post("/api/season-runs", json={"season": 2025})

    assert response.status_code == 422
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(SeasonRunRecord)) == 0


def test_retry_rejects_unsupported_stored_season_without_changing_run() -> None:
    factory = _factory()
    with factory() as session:
        season = Season(year=2025)
        session.add(season)
        session.flush()
        run = _record(season.id)
        session.add(run)
        session.commit()
        run_id = run.id
    client = TestClient(create_app(session_factory=factory, season_cycle_factory=_cycle_factory))

    response = client.post(f"/api/season-runs/{run_id}/retry")

    assert response.status_code == 422
    with factory() as session:
        stored = session.get(SeasonRunRecord, run_id)
        assert stored.status == "failed"
        assert stored.steps == []


@pytest.mark.parametrize(
    ("query", "expected_count"), [("", 20), ("?limit=2", 2), ("?limit=100", 25)]
)
def test_list_limits_recent_records_and_preserves_total(query: str, expected_count: int) -> None:
    factory = _factory()
    with factory() as session:
        season_id = session.scalar(select(Season.id))
        session.add_all([_record(season_id) for _ in range(25)])
        session.commit()
    client = TestClient(create_app(session_factory=factory, season_cycle_factory=_cycle_factory))

    response = client.get(f"/api/season-runs{query}")

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == expected_count
    assert body["total"] == 25
    assert [item["id"] for item in body["items"]] == list(range(25, 25 - expected_count, -1))


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_list_rejects_out_of_bounds_limit(limit: int) -> None:
    client = TestClient(create_app(session_factory=_factory(), season_cycle_factory=_cycle_factory))

    response = client.get(f"/api/season-runs?limit={limit}")

    assert response.status_code == 422


@pytest.mark.parametrize("retry", [False, True])
def test_cycle_internal_failure_returns_generic_error(retry: bool) -> None:
    factory = _factory()
    with factory() as session:
        run = _record(session.scalar(select(Season.id)))
        session.add(run)
        session.commit()
        run_id = run.id

    def broken_factory(_session):
        raise RuntimeError("secret-token=/private/path")

    client = TestClient(create_app(session_factory=factory, season_cycle_factory=broken_factory))

    response = (
        client.post(f"/api/season-runs/{run_id}/retry")
        if retry
        else client.post("/api/season-runs", json={"season": 2026})
    )

    assert response.status_code == 500
    assert response.json()["detail"]
    assert "secret-token" not in response.text
    assert "/private/path" not in response.text


@pytest.mark.parametrize("listing", [False, True])
def test_history_hides_stored_internal_errors_without_mutating_records(listing: bool) -> None:
    factory = _factory()
    with factory() as session:
        run = _record(session.scalar(select(Season.id)))
        run.error = "secret-token=/private/path"
        session.add(run)
        session.flush()
        session.add(
            SeasonRunStepRecord(
                season_run_id=run.id,
                round_number=13,
                step_name="official_results",
                status="failed",
                started_at=run.started_at,
                error="secret-token=/private/path",
                error_kind="internal",
            )
        )
        session.commit()
        run_id = run.id
    client = TestClient(create_app(session_factory=factory, season_cycle_factory=_cycle_factory))

    response = client.get("/api/season-runs" if listing else f"/api/season-runs/{run_id}")

    assert response.status_code == 200
    assert "secret-token" not in response.text
    assert "/private/path" not in response.text
    with factory() as session:
        stored = session.get(SeasonRunRecord, run_id)
        assert stored.error == "secret-token=/private/path"
        assert stored.steps[0].error == "secret-token=/private/path"

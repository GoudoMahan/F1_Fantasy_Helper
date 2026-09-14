from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.persistence.forecast_models import ForecastRunRecord
from app.persistence.recommendation_models import RecommendationRunRecord
from app.seed.import_2026 import load_event_calendar
from app.seed.load_seed import load_seed
from app.services import next_event

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_optimizer_endpoint_returns_legal_lineups_and_honors_lock() -> None:
    # Arrange
    client = _seeded_client()
    drivers = client.get("/api/assets?season=2026&kind=driver").json()["items"]
    kimi_id = next(item["id"] for item in drivers if item["name"] == "Kimi Antonelli")

    # Act
    response = client.post(
        "/api/recommendations/optimize",
        json={
            "strategy": "balanced",
            "budgetTenths": 1000,
            "lockedIds": [kimi_id],
            "excludedIds": [],
        },
    )

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert len(body["lineups"]) == 3
    for lineup in body["lineups"]:
        assert len(lineup["drivers"]) == 5
        assert len(lineup["constructors"]) == 2
        assert lineup["totalCostTenths"] <= 1000
        assert kimi_id in [asset["assetId"] for asset in lineup["drivers"]]
        assert lineup["legalityVerified"] is True


def test_optimizer_endpoint_excluding_every_asset_rejects_without_writes() -> None:
    # Arrange
    factory = _seeded_factory()
    client = TestClient(create_app(session_factory=factory, clock=_pre_lock_clock))
    asset_ids = [item["id"] for item in client.get("/api/assets?season=2026").json()["items"]]

    # Act
    response = client.post(
        "/api/recommendations/optimize",
        json={"excludedIds": asset_ids},
    )

    # Assert
    assert response.status_code == 422
    assert response.json() == {"detail": "No feasible lineup satisfies the constraints"}
    assert _count_recommendations(factory) == 0
    assert _count_forecasts(factory) == 0


def test_optimizer_endpoint_with_too_many_locked_drivers_rejects_without_writes() -> None:
    # Arrange
    factory = _seeded_factory()
    client = TestClient(create_app(session_factory=factory, clock=_pre_lock_clock))
    drivers = client.get("/api/assets?season=2026&kind=driver").json()["items"]

    # Act
    response = client.post(
        "/api/recommendations/optimize",
        json={"lockedIds": [item["id"] for item in drivers[:6]]},
    )

    # Assert
    assert response.status_code == 422
    assert response.json() == {"detail": "No feasible lineup satisfies the constraints"}
    assert _count_recommendations(factory) == 0
    assert _count_forecasts(factory) == 0


def test_optimizer_endpoint_persists_and_reuses_identical_recommendation() -> None:
    # Arrange
    factory = _seeded_factory()
    times = iter(
        (
            datetime(2026, 7, 20, 12, tzinfo=UTC),
            datetime(2026, 7, 20, 12, tzinfo=UTC),
            datetime(2026, 7, 20, 13, tzinfo=UTC),
            datetime(2026, 7, 20, 12, tzinfo=UTC),
            datetime(2026, 7, 20, 12, tzinfo=UTC),
            datetime(2026, 7, 20, 13, tzinfo=UTC),
        )
    )
    client = TestClient(create_app(session_factory=factory, clock=lambda: next(times)))
    payload = {"strategy": "balanced", "budgetTenths": 1000, "lockedIds": [], "excludedIds": []}

    # Act
    first = client.post("/api/recommendations/optimize", json=payload)
    second = client.post("/api/recommendations/optimize", json=payload)

    # Assert
    assert first.status_code == 200
    assert first.json()["recommendationRunId"] > 0
    assert second.json()["recommendationRunId"] == first.json()["recommendationRunId"]
    assert second.json()["reused"] is True
    assert second.json()["generatedAt"] == first.json()["generatedAt"]


def test_optimizer_endpoint_after_lock_recommends_for_later_unlocked_event() -> None:
    # Arrange
    factory = _seeded_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 25, 14, 1, tzinfo=UTC),
        )
    )

    # Act
    response = client.post("/api/recommendations/optimize", json={})

    # Assert
    assert response.status_code == 200
    assert response.json()["targetRound"] == 12
    assert _count_recommendations(factory) == 1


def test_optimizer_endpoint_rejects_after_final_event_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    calendar = load_event_calendar()
    monkeypatch.setattr(
        next_event,
        "load_event_calendar",
        lambda: calendar.model_copy(update={"events": calendar.events[:11]}),
    )
    factory = _seeded_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 25, 14, 1, tzinfo=UTC),
        )
    )

    # Act
    response = client.post("/api/recommendations/optimize", json={})

    # Assert
    assert response.status_code == 404
    assert _count_recommendations(factory) == 0


def test_optimizer_endpoint_rechecks_clock_before_persisting_recommendation() -> None:
    # Arrange
    factory = _seeded_factory()
    times = iter(
        (
            datetime(2026, 7, 25, 13, 59, tzinfo=UTC),
            datetime(2026, 7, 25, 13, 59, tzinfo=UTC),
            datetime(2026, 7, 25, 14, 1, tzinfo=UTC),
        )
    )
    client = TestClient(create_app(session_factory=factory, clock=lambda: next(times)))

    # Act
    response = client.post("/api/recommendations/optimize", json={})

    # Assert
    assert response.status_code == 409
    assert _count_recommendations(factory) == 0


def test_optimizer_endpoint_returns_the_simulated_lineup_median() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.post("/api/recommendations/optimize", json={})

    # Assert
    assert response.status_code == 200
    for lineup in response.json()["lineups"]:
        assert lineup["p10"] <= lineup["median"] <= lineup["p90"]
        assert lineup["median"] != lineup["expected"]


def _seeded_client() -> TestClient:
    factory = _seeded_factory()
    return TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 20, 12, tzinfo=UTC),
        )
    )


def _seeded_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        load_seed(session, SEED_PATH)
    return factory


def _count_recommendations(factory: sessionmaker[Session]) -> int:
    with factory() as session:
        return session.scalar(select(func.count(RecommendationRunRecord.id))) or 0


def _count_forecasts(factory: sessionmaker[Session]) -> int:
    with factory() as session:
        return session.scalar(select(func.count(ForecastRunRecord.id))) or 0


def _pre_lock_clock() -> datetime:
    return datetime(2026, 7, 20, 12, tzinfo=UTC)

from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.persistence.models import Season
from app.services.season_cycle import CycleOperations, SeasonCycleService


def test_season_run_api_returns_detail_then_lists_recent_runs() -> None:
    # Arrange
    factory = _factory()
    client = TestClient(create_app(session_factory=factory, season_cycle_factory=_cycle_factory))

    # Act
    created = client.post("/api/season-runs", json={"season": 2026, "trigger": "manual"})
    listed = client.get("/api/season-runs")

    # Assert
    assert created.status_code == 201
    assert created.json()["season"] == 2026
    assert created.json()["status"] == "succeeded"
    assert len(created.json()["steps"]) == 6
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == created.json()["id"]


def test_season_run_api_returns_404_for_missing_run() -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_factory(), season_cycle_factory=_cycle_factory))

    # Act
    response = client.get("/api/season-runs/999")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == "Season run not found"


def test_season_run_api_rejects_invalid_season() -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_factory(), season_cycle_factory=_cycle_factory))

    # Act
    response = client.post("/api/season-runs", json={"season": 2022, "trigger": "manual"})

    # Assert
    assert response.status_code == 422


def _factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        session.add(Season(year=2026))
        session.commit()
    return factory


def _cycle_factory(session: Session) -> SeasonCycleService:
    return SeasonCycleService(
        session=session,
        clock=lambda: datetime(2026, 8, 31, tzinfo=UTC),
        planner=lambda: (4,),
        operations=CycleOperations(
            fantasy_snapshot=_complete,
            official_results=_complete,
            score_breakdown=_complete,
            forecast_review=_complete,
            backtest_cache=_complete,
            next_forecasts=_complete,
        ),
        sleeper=lambda _: None,
        notifier=lambda _: None,
    )


def _complete(_: int) -> None:
    return None

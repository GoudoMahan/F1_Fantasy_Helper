from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.seed.load_seed import load_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"
NOW = datetime(2026, 7, 20, 12, tzinfo=UTC)


def test_meta_status_summarizes_latest_complete_round() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.get("/api/meta/status?season=2026")

    # Assert
    assert response.status_code == 200
    assert response.json()["latestRound"] == 11
    assert response.json()["eventName"] == "Hungarian Grand Prix"
    assert response.json()["driverCount"] == 22
    assert response.json()["constructorCount"] == 11
    assert response.json()["source"]["isStale"] is False


def test_events_lists_available_complete_snapshots() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.get("/api/events?season=2026")

    # Assert
    assert response.status_code == 200
    assert response.json()["items"] == [
        {
            "roundNumber": 11,
            "eventName": "Hungarian Grand Prix",
            "recordCount": 33,
            "fetchedAt": "2026-07-20T00:00:00Z",
        }
    ]


def test_rules_endpoint_uses_camel_case_and_versioned_source() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.get("/api/rules/2026")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["version"] == "2026.1"
    assert body["team"]["budgetTenths"] == 1000
    assert body["transfers"]["extraTransferPenalty"] == -10
    assert body["source"]["url"] == "https://fantasy.formula1.com/en/game-rules"


def test_unknown_rules_season_returns_not_found() -> None:
    # Arrange and Act
    response = _seeded_client().get("/api/rules/2025")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == "Rules not found"


def _seeded_client() -> TestClient:
    factory = _session_factory()
    with factory() as session:
        load_seed(session, SEED_PATH)
    return TestClient(create_app(session_factory=factory, clock=lambda: NOW))


def _session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)

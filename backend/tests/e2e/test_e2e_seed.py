from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.e2e_seed import seed_e2e_database
from app.main import create_app


def test_e2e_seed_and_fixed_clock_select_unlocked_round_13() -> None:
    # Arrange
    factory = _seeded_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/next?strategy=balanced")

    # Assert
    assert response.status_code == 200
    assert response.json()["targetRound"] == 13
    assert response.json()["eventName"] == "Italian Grand Prix"
    assert response.json()["isLocked"] is False


def test_e2e_seed_provides_deterministic_backtest_history() -> None:
    # Arrange
    factory = _seeded_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 9, 8, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/backtest?strategy=balanced")

    # Assert
    assert response.status_code == 200
    assert response.json()["observationCount"] > 0
    assert response.json()["targetRounds"][-1] == 12


def _seeded_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        seed_e2e_database(session)
    return factory

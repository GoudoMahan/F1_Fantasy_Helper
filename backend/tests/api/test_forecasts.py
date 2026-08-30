from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_next_forecast_returns_explainable_hungarian_predictions() -> None:
    # Arrange
    factory = _history_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 20, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/next?strategy=balanced")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["targetRound"] == 11
    assert body["eventName"] == "Hungarian Grand Prix"
    assert body["modelVersion"] == "baseline-2026.1"
    assert len(body["drivers"]) == 22
    assert len(body["constructors"]) == 11
    assert body["drivers"][0]["name"] == "Kimi Antonelli"
    assert body["drivers"][0]["p10"] <= body["drivers"][0]["expected"] + 30
    assert body["drivers"][0]["explanations"][0]["code"] == "recent_form"
    price = body["drivers"][0]["priceDirection"]
    total = price["upProbability"] + price["stayProbability"] + price["downProbability"]
    assert round(total, 6) == 1


def test_next_forecast_tracks_current_official_calendar() -> None:
    # Arrange
    client = TestClient(
        create_app(
            session_factory=_history_factory(through_round=12),
            clock=lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/next?strategy=balanced")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["targetRound"] == 13
    assert body["eventName"] == "Italian Grand Prix"


def _history_factory(through_round: int = 11) -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    seed = parse_seed(SEED_PATH)
    with factory() as session:
        repository = SnapshotRepository(session)
        for round_number in range(1, through_round + 1):
            assets = tuple(
                replace(asset, season_points=int(asset.season_points * min(round_number, 10) / 10))
                for asset in seed.assets
            )
            repository.save_validated(
                replace(
                    seed,
                    round_number=round_number,
                    event_name=(
                        "Hungarian Grand Prix" if round_number == 11 else f"Round {round_number}"
                    ),
                    raw_content=f"fixture-round-{round_number}",
                    assets=assets,
                )
            )
    return factory

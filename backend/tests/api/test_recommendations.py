from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.seed.load_seed import load_seed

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


def _seeded_client() -> TestClient:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        load_seed(session, SEED_PATH)
    return TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 20, 12, tzinfo=UTC),
        )
    )

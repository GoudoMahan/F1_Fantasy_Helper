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


def test_personal_team_create_list_and_delete() -> None:
    # Arrange
    client = _seeded_client()
    drivers = client.get("/api/assets?season=2026&kind=driver").json()["items"]
    constructors = client.get("/api/assets?season=2026&kind=constructor").json()["items"]
    selected = sorted(drivers, key=lambda item: item["priceTenths"])[:5]
    selected += sorted(constructors, key=lambda item: item["priceTenths"])[:2]

    # Act
    created = client.post(
        "/api/personal-teams",
        json={
            "name": "匈牙利阵容",
            "assetIds": [item["id"] for item in selected],
            "budgetTenths": 1000,
        },
    )
    listed = client.get("/api/personal-teams")
    advice = client.get(f"/api/personal-teams/{created.json()['id']}/advice")
    deleted = client.delete(f"/api/personal-teams/{created.json()['id']}")

    # Assert
    assert created.status_code == 201
    assert created.json()["name"] == "匈牙利阵容"
    assert len(created.json()["assetIds"]) == 7
    assert listed.json()["items"] == [created.json()]
    assert advice.status_code == 200
    assert advice.json()["eventName"] == "Hungarian Grand Prix"
    assert advice.json()["action"] in {"keep", "transfer"}
    assert "conservativeNetGain" in advice.json()
    assert deleted.status_code == 204
    assert client.get("/api/personal-teams").json()["items"] == []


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
            clock=lambda: datetime(2026, 7, 20, tzinfo=UTC),
        )
    )

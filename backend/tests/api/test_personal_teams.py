from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.domain.assets import SnapshotPhase
from app.main import create_app
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import load_seed, parse_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_personal_team_create_list_and_delete() -> None:
    # Arrange
    client = _seeded_client()
    selected = _selected_assets(client)

    # Act
    created = _create_team(client, selected)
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
    assert advice.json()["transferPenalty"] == 0
    assert "恢复" in advice.json()["chipReason"]
    assert advice.json()["transferCount"] > 3
    result = advice.json()
    held = {item["id"] for item in selected}
    if result["action"] == "transfer":
        held -= {item["assetId"] for item in result["outgoing"]}
        held.update(item["assetId"] for item in result["incoming"])
    assert result["boostDriver"]["assetId"] in held
    assert advice.json()["chipRecommendation"] == "limitless"
    assert "当前策略" in advice.json()["chipReason"]
    assert deleted.status_code == 204
    assert client.get("/api/personal-teams").json()["items"] == []


def test_personal_team_update_changes_strategy_state() -> None:
    # Arrange
    client = _seeded_client()
    selected = _selected_assets(client)
    asset_ids = [item["id"] for item in selected]
    created = client.post(
        "/api/personal-teams",
        json={"name": "策略阵容", "assetIds": asset_ids, "budgetTenths": 1000},
    ).json()

    # Act
    response = client.put(
        f"/api/personal-teams/{created['id']}",
        json={
            "name": "意大利策略阵容",
            "assetIds": asset_ids,
            "budgetTenths": 1000,
            "freeTransfers": 3,
            "boostedDriverId": selected[0]["id"],
            "activeChip": "limitless",
            "usedChips": ["wildcard"],
        },
    )

    # Assert
    assert response.status_code == 200
    assert response.json()["freeTransfers"] == 3
    assert response.json()["activeChip"] == "limitless"
    assert response.json()["usedChips"] == ["wildcard"]


def test_budget_projection_skips_future_and_pre_event_snapshots():
    client = _seeded_client()
    assert client.get("/api/budget-projections").status_code == 404
    factory = _session_factory()
    now = datetime(2026, 12, 14, tzinfo=UTC)
    seed = parse_seed(SEED_PATH)
    with factory() as session:
        for number in range(1, 10):
            SnapshotRepository(session).save_validated(replace(
                seed, round_number=number, raw_content=f"round-{number}",
                fetched_at=now.replace(day=number + 6),
                snapshot_phase=SnapshotPhase.PRE_EVENT if number == 8 else SnapshotPhase.FINAL,
                assets=tuple(
                    replace(a, round_points=10 if number <= 4 else 50, round_change_tenths=0)
                    for a in seed.assets
                ),
            ))
    client = TestClient(create_app(session_factory=factory, clock=lambda: now))
    body = client.get("/api/budget-projections").json()
    assert body["throughRound"] == 7
    assert body["seasonEnded"] is True
    assert len(body["items"]) == 33
    assert body["items"][0]["changesTenths"] == [0, 0, 0]
    assert min(body["items"][0]["samples"]) > 0
    selected = _selected_assets(client)
    team = _create_team(client, selected).json()
    result = client.get(f"/api/personal-teams/{team['id']}/chip-replay")
    assert result.status_code == 200
    rounds = result.json()["rounds"]
    assert [row["roundNumber"] for row in rounds] == list(range(2, 8))
    assert rounds[0]["x3Boost"] == 20
    assert rounds[0]["limitless"] == rounds[0]["wildcard"] == 0
    outlook = result.json()["outlook"]
    assert outlook["historical"] and outlook["throughRound"] == 4
    assert outlook["rounds"] == [5, 6, 7]
    assert [row["chip"] for row in outlook["options"]] == ["limitless", "x3_boost"]
    assert outlook["options"][1]["nowGain"] == 20
    assert outlook["options"][1]["laterGain"] == 20
    assert rounds[-1]["x3Boost"] == 100
    assert client.get("/api/personal-teams/999/chip-replay").status_code == 404


def _selected_assets(client: TestClient) -> list[dict]:
    drivers = client.get("/api/assets?season=2026&kind=driver").json()["items"]
    teams = client.get("/api/assets?season=2026&kind=constructor").json()["items"]
    selected = sorted(drivers, key=lambda item: item["priceTenths"])[:5]
    return selected + sorted(teams, key=lambda item: item["priceTenths"])[:2]


def _create_team(client: TestClient, selected: list[dict]):
    return client.post(
        "/api/personal-teams",
        json={
            "name": "匈牙利阵容",
            "assetIds": [item["id"] for item in selected],
            "budgetTenths": 1000,
            "freeTransfers": 3,
            "boostedDriverId": selected[0]["id"],
            "activeChip": "limitless",
            "usedChips": ["wildcard"],
        },
    )


def _session_factory():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def _seeded_client() -> TestClient:
    factory = _session_factory()
    with factory() as session:
        load_seed(session, SEED_PATH)
    return TestClient(
        create_app(
            session_factory=factory,
            clock=lambda: datetime(2026, 7, 20, tzinfo=UTC),
        )
    )

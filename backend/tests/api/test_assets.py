from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.persistence.models import AssetSnapshot
from app.seed.load_seed import load_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"
NOW = datetime(2026, 7, 20, 12, tzinfo=UTC)


def test_assets_endpoint_returns_latest_drivers_and_source_metadata() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.get("/api/assets?season=2026&kind=driver")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert len(body["items"]) == 22
    assert body["items"][0]["name"] == "Kimi Antonelli"
    assert body["items"][0]["priceTenths"] == 256
    assert body["items"][0]["metrics"]["status"] == "insufficient_history"
    assert body["source"]["url"].startswith("https://fantasy.formula1.com/")
    assert body["source"]["confidence"] == "verified_public"
    assert body["source"]["parserVersion"] == "fantasy-json-v1"
    assert body["source"]["isStale"] is False


def test_asset_detail_returns_history_and_current_metrics() -> None:
    # Arrange
    client = _seeded_client()
    asset_id = client.get("/api/assets?season=2026&kind=driver").json()["items"][0]["id"]

    # Act
    response = client.get(f"/api/assets/{asset_id}")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["name"] == "Kimi Antonelli"
    assert body["metrics"]["pointsPerMillion"] == 15.6641
    assert body["history"] == [
        {
            "roundNumber": 11,
            "eventName": "Hungarian Grand Prix",
            "priceTenths": 256,
            "seasonPoints": 401,
            "selectionPercent": 37.0,
            "roundChangeTenths": 3,
        }
    ]


def test_unknown_selection_is_null_in_list_detail_and_history() -> None:
    factory = _session_factory()
    with factory() as session:
        load_seed(session, SEED_PATH)
        session.query(AssetSnapshot).update({AssetSnapshot.selection_percent: None})
        session.commit()
    client = TestClient(create_app(session_factory=factory, clock=lambda: NOW))

    asset = client.get("/api/assets?season=2026&kind=driver").json()["items"][0]
    detail = client.get(f"/api/assets/{asset['id']}").json()

    assert asset["selectionPercent"] is None
    assert detail["selectionPercent"] is None
    assert detail["history"][0]["selectionPercent"] is None


def test_unknown_asset_returns_not_found() -> None:
    # Arrange
    client = _seeded_client()

    # Act
    response = client.get("/api/assets/99999")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == "Asset not found"


def test_coverage_and_asset_reads_skip_raw_snapshot_payloads() -> None:
    factory = _session_factory()
    with factory() as session:
        load_seed(session, SEED_PATH)
        engine = session.get_bind()
    statements = []

    @event.listens_for(engine, "before_cursor_execute")
    def record_sql(_conn, _cursor, statement, *_args):
        statements.append(statement)

    with TestClient(create_app(session_factory=factory, clock=lambda: NOW)) as client:
        for path in ("/api/ingestion/status", "/api/assets?season=2026&kind=driver",
                     "/api/assets/1", "/api/meta/status?season=2026"):
            assert client.get(path).status_code == 200
    assert any("source_snapshots" in sql for sql in statements)
    assert all("raw_content" not in sql for sql in statements)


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

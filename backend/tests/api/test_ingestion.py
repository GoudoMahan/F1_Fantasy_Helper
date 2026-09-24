import shutil
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.main import create_app
from app.persistence.models import AssetSnapshot

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_manual_refresh_imports_complete_snapshot(tmp_path: Path) -> None:
    # Arrange
    import_root = tmp_path / "imports"
    import_root.mkdir()
    shutil.copyfile(SEED_PATH, import_root / "round_11.json")
    factory = _session_factory()
    client = TestClient(create_app(session_factory=factory, import_root=import_root))

    # Act
    response = client.post("/api/ingestion/refresh", json=_request("manual_json"))

    # Assert
    assert response.status_code == 200
    assert response.json()["status"] == "imported"
    assert response.json()["record_count"] == 33
    with factory() as session:
        assert session.scalar(select(func.count(AssetSnapshot.id))) == 33


def test_refresh_rejects_arbitrary_source_url(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_session_factory(), import_root=tmp_path))
    request = {**_request("fantasy_public"), "source_url": "https://attacker.test/data"}

    # Act
    response = client.post("/api/ingestion/refresh", json=request)

    # Assert
    assert response.status_code == 422


def test_manual_refresh_cannot_escape_import_directory(tmp_path: Path) -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_session_factory(), import_root=tmp_path))
    request = {**_request("manual_json"), "filename": "../secret.json"}

    # Act
    response = client.post("/api/ingestion/refresh", json=request)

    # Assert
    assert response.status_code == 200
    assert response.json()["status"] == "fetch_failed"
    assert "inside the import directory" in response.json()["errors"][0]


def test_data_status_reports_calendar_and_per_round_coverage(tmp_path: Path) -> None:
    # Arrange
    import_root = tmp_path / "imports"
    import_root.mkdir()
    shutil.copyfile(SEED_PATH, import_root / "round_11.json")
    factory = _session_factory()
    client = TestClient(
        create_app(
            session_factory=factory,
            import_root=import_root,
            clock=lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        )
    )
    client.post("/api/ingestion/refresh", json=_request("manual_json"))

    # Act
    response = client.get("/api/ingestion/status")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["nextEvent"]["roundNumber"] == 13
    assert body["nextEvent"]["eventName"] == "Italian Grand Prix"
    assert body["nextEvent"]["lockSession"] == "qualifying"
    assert body["nextEvent"]["lockAt"] == "2026-09-05T14:00:00Z"
    assert len(body["events"]) == 23
    round_11 = body["events"][10]
    assert round_11["fantasyPhase"] == "pre_event"
    assert round_11["lockAt"] == "2026-07-25T14:00:00Z"
    assert round_11["canRefresh"] is True
    assert round_11["hasRaceResult"] is False
    assert round_11["hasScoreBreakdown"] is False
    assert body["events"][12]["canRefresh"] is True
    assert body["events"][13]["canRefresh"] is False


def test_data_status_marks_rounds_through_next_event_refreshable(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(
        create_app(
            session_factory=_session_factory(),
            import_root=tmp_path,
            clock=lambda: datetime(2026, 9, 14, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/ingestion/status")

    # Assert
    events = response.json()["events"]
    assert events[13]["canRefresh"] is True
    assert events[14]["canRefresh"] is True
    assert events[15]["canRefresh"] is False


def test_official_refresh_rejects_round_outside_verified_fantasy_manifest(
    tmp_path: Path,
) -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_session_factory(), import_root=tmp_path))

    # Act
    response = client.post("/api/ingestion/official/14")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"] == (
        "round 14 is not available in the 2026 official manifest"
    )


def _request(source: str) -> dict[str, object]:
    return {
        "source": source,
        "season": 2026,
        "round_number": 11,
        "event_name": "Hungarian Grand Prix",
        "filename": "round_11.json" if source == "manual_json" else None,
    }


def _session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)

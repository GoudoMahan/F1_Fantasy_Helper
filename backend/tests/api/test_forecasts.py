from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.domain.assets import NormalizedBatch, SnapshotPhase
from app.forecasting.models import ForecastStrategy
from app.main import create_app
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services import backtesting
from app.services.backtesting import BacktestQueryService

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


def test_generate_forecast_persists_and_reuses_versioned_run() -> None:
    # Arrange
    client = TestClient(
        create_app(
            session_factory=_history_factory(),
            clock=lambda: datetime(2026, 7, 20, 12, tzinfo=UTC),
        )
    )

    # Act
    first = client.post("/api/forecasts/next/generate?strategy=balanced")
    second = client.post("/api/forecasts/next/generate?strategy=balanced")

    # Assert
    assert first.status_code == 201
    assert first.json()["forecast"]["targetRound"] == 11
    assert first.json()["reused"] is False
    assert second.json()["runId"] == first.json()["runId"]
    assert second.json()["reused"] is True


def test_backtest_uses_only_pre_lock_inputs() -> None:
    # Arrange
    client = TestClient(
        create_app(
            session_factory=_history_factory(through_round=12, with_round_points=True),
            clock=lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/backtest?strategy=balanced")

    # Assert
    body = response.json()
    assert response.status_code == 200
    assert body["observationCount"] == 66
    assert body["targetRounds"] == [11, 12]
    assert body["latestBiasDirection"] in ("over", "under", "neutral")
    assert 0 <= body["intervalCoverage"] <= 1


def test_backtest_reuses_matching_persisted_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    calls = 0
    original = backtesting.rolling_backtest

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(backtesting, "rolling_backtest", counted)

    client = TestClient(
        create_app(
            session_factory=_history_factory(through_round=12, with_round_points=True),
            clock=lambda: datetime(2026, 8, 30, 12, tzinfo=UTC),
        )
    )

    # Act
    first = client.get("/api/forecasts/backtest?strategy=balanced")
    second = client.get("/api/forecasts/backtest?strategy=balanced")

    # Assert
    assert first.status_code == 200
    assert second.status_code == 200
    assert calls == 1
    assert second.json()["generatedAt"] == first.json()["generatedAt"]
    assert second.json()["throughRound"] == 12
    assert second.json()["stale"] is False
    assert len(second.json()["inputFingerprint"]) == 64


def test_backtest_cache_hit_does_not_build_complete_cases(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)
    clock = _backtest_clock
    with factory() as session:
        assert BacktestQueryService(session, clock).run(ForecastStrategy.BALANCED) is not None

    def fail_if_called(_self):
        raise AssertionError("cache hit must not build cases")

    monkeypatch.setattr(BacktestQueryService, "_cases", fail_if_called)

    # Act
    with factory() as session:
        report = BacktestQueryService(session, clock).run(ForecastStrategy.BALANCED)

    # Assert
    assert report is not None
    assert report.stale is False
    assert report.through_round == 12


def test_backtest_recalculation_failure_returns_latest_strategy_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)
    clock = _backtest_clock
    with factory() as session:
        assert BacktestQueryService(session, clock).run(ForecastStrategy.BALANCED) is not None
        SnapshotRepository(session).save_validated(
            _round_seed(parse_seed(SEED_PATH), 13, with_round_points=True)
        )

    def fail_to_build(_self):
        raise RuntimeError("synthetic recalculation failure")

    monkeypatch.setattr(BacktestQueryService, "_cases", fail_to_build)

    # Act
    with factory() as session:
        report = BacktestQueryService(session, clock).run(ForecastStrategy.BALANCED)

    # Assert
    assert report is not None
    assert report.stale is True
    assert report.through_round == 12


def _history_factory(
    through_round: int = 11,
    with_round_points: bool = False,
) -> sessionmaker[Session]:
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
            repository.save_validated(_round_seed(seed, round_number, with_round_points))
    return factory


def _backtest_clock() -> datetime:
    return datetime(2026, 8, 30, 12, tzinfo=UTC)


def _round_seed(
    seed: NormalizedBatch,
    round_number: int,
    with_round_points: bool,
) -> NormalizedBatch:
    assets = tuple(
        replace(
            asset,
            season_points=int(asset.season_points * min(round_number, 10) / 10),
            round_points=round_number if with_round_points else None,
        )
        for asset in seed.assets
    )
    return replace(
        seed,
        round_number=round_number,
        event_name="Hungarian Grand Prix" if round_number == 11 else f"Round {round_number}",
        raw_content=f"fixture-round-{round_number}",
        snapshot_phase=SnapshotPhase.FINAL if with_round_points else seed.snapshot_phase,
        assets=assets,
    )

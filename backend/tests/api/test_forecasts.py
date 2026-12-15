from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.domain.assets import NormalizedBatch, SnapshotPhase
from app.forecasting.models import ForecastStrategy
from app.main import create_app
from app.persistence.models import AssetRecord, Event, SourceSnapshot
from app.persistence.repositories import SnapshotRepository
from app.seed.import_2026 import load_event_calendar
from app.seed.load_seed import parse_seed
from app.services import backtest_input_signatures, backtesting
from app.services.backtesting import BacktestQueryService
from app.services.forecast_review_queries import ForecastReviewQueryService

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
    assert body["lockSession"] == "qualifying"
    assert body["lockAt"] == "2026-09-05T14:00:00Z"
    assert body["isLocked"] is False


def test_next_forecast_selects_later_unlocked_event_after_official_deadline() -> None:
    # Arrange
    client = TestClient(
        create_app(
            session_factory=_history_factory(through_round=12),
            clock=lambda: datetime(2026, 9, 5, 14, 1, tzinfo=UTC),
        )
    )

    # Act
    response = client.get("/api/forecasts/next?strategy=balanced")

    # Assert
    assert response.status_code == 200
    assert response.json()["targetRound"] == 14
    assert response.json()["eventName"] == "Spanish Grand Prix"
    assert response.json()["isLocked"] is False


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


def test_reconstructed_backtest_uses_prior_finals_without_polluting_strict_history() -> None:
    factory = _history_factory(through_round=3, with_round_points=True)
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))
    url = "/api/forecasts/backtest"
    assert client.get(url).status_code == 404
    replay = client.get(url + "?mode=reconstructed")
    assert replay.status_code == 200
    data = replay.json()
    assert data["mode"] == "reconstructed"
    assert data["targetRounds"] == [2, 3]
    assert data["observationCount"] == 66
    assert data["roundDetails"][0]["topMisses"][0]["expected"] == 1
    assert data["roundDetails"][0]["topMisses"][0]["actual"] == 2
    assert client.get(url + "?mode=reconstructed").json() == data
    assert client.get(url).status_code == 404
    assert client.get("/api/forecasts/reviews").json()["backtestRounds"] == []
    assert client.get(url + "?mode=unknown").status_code == 422


def test_public_archive_excludes_late_evidence_and_old_seats() -> None:
    from app.services import backtest_cases

    locks = {e.round_number: e.lock_at for e in load_event_calendar().events}
    assert not backtest_cases.archive_history(locks[11], 11)
    prior = backtest_cases.archive_history(locks[14], 14)
    assert len(prior[13]) == 33
    assert prior[13]["L. Lawson"].points == 25
    assert "I. Hadjar" not in prior[13]
    assert 14 not in prior
    assert 13 not in backtest_cases.archive_history(prior[13]["L. Lawson"].published, 14)


def test_archive_uses_external_scores_not_local_fixture_or_placeholder_prices() -> None:
    factory = _history_factory(through_round=12, with_round_points=True)
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))
    url = "/api/forecasts/backtest"
    archive = client.get(url + "?mode=archive").json()
    assert archive["targetRounds"] == [12]
    detail = archive["roundDetails"][0]
    assert detail["priceDirectionAccuracy"] is None
    assert all(m["predictedPriceDirection"] is None for m in detail["topMisses"])
    assert any(m["expected"] > 20 for m in detail["topMisses"])
    assert client.get(url).json()["targetRounds"] == [11, 12]
    assert client.get(url + "?mode=archive").json() == archive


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
    assert [detail["targetRound"] for detail in body["roundDetails"]] == [11, 12]
    first_detail = body["roundDetails"][0]
    assert first_detail["observationCount"] == 33
    assert 0 <= first_detail["priceDirectionAccuracy"] <= 1
    assert len(first_detail["topMisses"]) == 5
    assert first_detail["topMisses"][0]["assetId"] > 0
    assert first_detail["topMisses"][0]["kind"] in ("driver", "constructor")
    assert first_detail["topMisses"][0]["predictedPriceDirection"] in ("stay", "up", "down")
    assert first_detail["topMisses"][0]["actualPriceDirection"] in ("stay", "up", "down")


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


def test_backtest_recalculation_failure_without_summary_propagates_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)

    def fail_to_build(_self):
        raise RuntimeError("synthetic recalculation failure")

    monkeypatch.setattr(BacktestQueryService, "_cases", fail_to_build)

    # Act and Assert
    with factory() as session, pytest.raises(RuntimeError, match="synthetic recalculation failure"):
        BacktestQueryService(session, _backtest_clock).run(ForecastStrategy.BALANCED)


def test_backtest_signature_changes_with_prediction_inputs(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)
    with factory() as session:
        service = BacktestQueryService(session, _backtest_clock)
        first = service._input_signature()
        assert first is not None

        # Act and Assert: asset identity and source phase are forecast inputs.
        asset = session.scalar(select(AssetRecord).order_by(AssetRecord.id))
        source = session.scalar(select(SourceSnapshot).order_by(SourceSnapshot.id))
        assert asset is not None
        assert source is not None
        asset.name = "Changed Driver Name"
        session.commit()
        second = service._input_signature()
        assert second is not None
        assert second.fingerprint != first.fingerprint

        source.snapshot_phase = "provisional"
        session.commit()
        third = service._input_signature()
        assert third is not None
        assert third.fingerprint != second.fingerprint

        calendar = load_event_calendar()
        changed_event = calendar.events[0].model_copy(update={"start_date": date(2026, 3, 1)})
        changed_calendar = calendar.model_copy(
            update={"events": (changed_event, *calendar.events[1:])}
        )
        monkeypatch.setattr(
            backtest_input_signatures,
            "load_event_calendar",
            lambda: changed_calendar,
        )
        fourth = service._input_signature()
        assert fourth is not None
        assert fourth.fingerprint != third.fingerprint

        monkeypatch.setattr(backtest_input_signatures, "MODEL_SEED", 2027)
        fifth = service._input_signature()

    # Assert
    assert fifth is not None
    assert fifth.fingerprint != fourth.fingerprint


def test_backtest_cached_api_response_with_real_sqlite_stays_under_500ms(tmp_path: Path) -> None:
    # Arrange
    factory = _sqlite_history_factory(tmp_path, through_round=12, with_round_points=True)
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))
    assert client.get("/api/forecasts/backtest?strategy=balanced").status_code == 200

    # Act
    started = perf_counter()
    response = client.get("/api/forecasts/backtest?strategy=balanced")
    elapsed = perf_counter() - started

    # Assert
    assert response.status_code == 200
    assert elapsed < 0.5


def test_forecast_reviews_empty_database_returns_empty_collections() -> None:
    # Arrange
    factory = _empty_factory()
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))

    # Act
    response = client.get("/api/forecasts/reviews?strategy=balanced&limit=5")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "backtestRounds": [],
        "backtestStale": False,
        "backtestGeneratedAt": None,
        "backtestThroughRound": None,
        "backtestInputFingerprint": None,
        "savedRecommendations": [],
        "source": None,
    }


def test_forecast_reviews_mark_previous_details_stale_after_input_signature_changes() -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))
    backtest = client.get("/api/forecasts/backtest?strategy=balanced")
    assert backtest.status_code == 200

    # Act
    fresh = client.get("/api/forecasts/reviews?strategy=balanced&limit=5")
    with factory() as session:
        asset = session.scalar(select(AssetRecord).order_by(AssetRecord.id))
        assert asset is not None
        asset.name = "Changed after cached backtest"
        session.commit()
    stale = client.get("/api/forecasts/reviews?strategy=balanced&limit=5")

    # Assert
    assert fresh.status_code == 200
    assert fresh.json()["backtestStale"] is False
    assert fresh.json()["backtestInputFingerprint"] == backtest.json()["inputFingerprint"]
    assert fresh.json()["backtestThroughRound"] == 12
    assert fresh.json()["backtestGeneratedAt"] == backtest.json()["generatedAt"]
    assert stale.status_code == 200
    assert stale.json()["backtestStale"] is True
    assert stale.json()["backtestInputFingerprint"] == backtest.json()["inputFingerprint"]
    assert stale.json()["backtestRounds"] == fresh.json()["backtestRounds"]


def test_forecast_reviews_seeded_recommendation_returns_camel_case_fields() -> None:
    # Arrange
    factory = _history_factory(through_round=12, with_round_points=True)
    with factory() as session:
        season_id = session.scalar(select(AssetRecord.season_id).limit(1))
        assert season_id is not None
        session.add(Event(season_id=season_id, round_number=13, name="Italian Grand Prix"))
        session.commit()
    client = TestClient(create_app(session_factory=factory, clock=_backtest_clock))
    generated = client.post(
        "/api/recommendations/optimize",
        json={"strategy": "balanced", "budgetTenths": 1000},
    )
    assert generated.status_code == 200

    # Act
    response = client.get("/api/forecasts/reviews?strategy=balanced&limit=5")

    # Assert
    assert response.status_code == 200
    saved = response.json()["savedRecommendations"][0]
    assert saved["runId"] == generated.json()["recommendationRunId"]
    assert saved["targetRound"] == 13
    assert saved["status"] == "waiting_for_results"
    assert saved["lineups"][0]["actualPoints"] is None
    assert saved["lineups"][0]["median"] == generated.json()["lineups"][0]["median"]
    assert len(saved["lineups"][0]["assets"]) == 7
    assert response.json()["source"]["url"]


@pytest.mark.parametrize(
    "query",
    (
        "strategy=balanced&limit=0",
        "strategy=balanced&limit=21",
        "strategy=unknown&limit=5",
    ),
)
def test_forecast_reviews_reject_invalid_query_parameters(query: str) -> None:
    # Arrange
    client = TestClient(create_app(session_factory=_empty_factory(), clock=_backtest_clock))

    # Act
    response = client.get(f"/api/forecasts/reviews?{query}")

    # Assert
    assert response.status_code == 422


def test_forecast_reviews_internal_error_does_not_leak_details(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    def fail(_self, _strategy, _limit=5):
        raise RuntimeError("private database details")

    monkeypatch.setattr(ForecastReviewQueryService, "get", fail)
    client = TestClient(
        create_app(session_factory=_empty_factory(), clock=_backtest_clock),
        raise_server_exceptions=False,
    )

    # Act
    response = client.get("/api/forecasts/reviews")

    # Assert
    assert response.status_code == 500
    assert "private database details" not in response.text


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


def _empty_factory() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def _backtest_clock() -> datetime:
    return datetime(2026, 8, 30, 12, tzinfo=UTC)


def _sqlite_history_factory(
    tmp_path: Path,
    through_round: int,
    with_round_points: bool,
) -> sessionmaker[Session]:
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'backtest.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    seed = parse_seed(SEED_PATH)
    with factory() as session:
        repository = SnapshotRepository(session)
        for round_number in range(1, through_round + 1):
            repository.save_validated(_round_seed(seed, round_number, with_round_points))
    return factory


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

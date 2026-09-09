from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.forecast_models import ForecastRunRecord
from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
    RecommendationRunRecord,
)

ROUND_DETAILS_JSON = (
    '[{"target_round":12,"observation_count":1,"mae":2.0,"bias":-2.0,'
    '"interval_coverage":1.0,"price_direction_accuracy":1.0,"top_misses":[]}]'
)


@dataclass(frozen=True)
class SavedRecommendationFixture:
    run_id: int


def insert_recommendation_review_fixture(
    session: Session,
    *,
    with_final_snapshot: bool = False,
    generated_minute: int = 1,
    median: Decimal | None = Decimal("76.5"),
) -> SavedRecommendationFixture:
    season = _season(session)
    event = _event(session, season)
    assets = _assets(session, season)
    forecast = _forecast(session, event, generated_minute)
    recommendation = _recommendation(session, forecast, generated_minute)
    lineup = _lineup(session, recommendation, median)
    session.add_all(
        RecommendationLineupAssetRecord(
            lineup_id=lineup.id,
            asset_id=asset.id,
            asset_kind=asset.kind,
            slot_index=index if asset.kind == "driver" else index - 5,
            price_tenths=100,
            expected=Decimal("11.0"),
            p10=Decimal("8.0"),
            p90=Decimal("14.0"),
        )
        for index, asset in enumerate(assets)
    )
    if with_final_snapshot:
        _final_snapshot(session, event, assets)
    session.commit()
    return SavedRecommendationFixture(run_id=recommendation.id)


def _forecast(session: Session, event: Event, generated_minute: int) -> ForecastRunRecord:
    forecast = ForecastRunRecord(
        event_id=event.id,
        generated_at=datetime(2026, 9, 5, 12, generated_minute, tzinfo=UTC),
        strategy="balanced",
        model_version="baseline-2026.1",
        seed=2026,
        input_fingerprint=f"forecast-{generated_minute:02d}".ljust(64, "0"),
    )
    session.add(forecast)
    session.flush()
    return forecast


def insert_backtest_history(session: Session) -> None:
    session.add(
        BacktestSummaryRecord(
            model_version="baseline-2026.1",
            strategy="balanced",
            through_round=12,
            input_fingerprint="backtest".ljust(64, "0"),
            generated_at=datetime(2026, 8, 30, 12, tzinfo=UTC),
            observation_count=1,
            mae=Decimal("2.0"),
            bias=Decimal("-2.0"),
            interval_coverage=Decimal("1.0"),
            target_rounds="[12]",
            latest_bias_direction="under",
            round_details_json=ROUND_DETAILS_JSON,
        )
    )
    session.commit()


def _recommendation(
    session: Session,
    forecast: ForecastRunRecord,
    generated_minute: int,
) -> RecommendationRunRecord:
    recommendation = RecommendationRunRecord(
        forecast_run_id=forecast.id,
        generated_at=forecast.generated_at,
        strategy="balanced",
        budget_tenths=1000,
        locked_asset_ids_json="[]",
        excluded_asset_ids_json="[]",
        constraints_fingerprint=f"constraints-{generated_minute:02d}".ljust(64, "0"),
    )
    session.add(recommendation)
    session.flush()
    return recommendation


def _lineup(
    session: Session,
    recommendation: RecommendationRunRecord,
    median: Decimal | None,
) -> RecommendationLineupRecord:
    lineup = RecommendationLineupRecord(
        recommendation_run_id=recommendation.id,
        rank=1,
        total_cost_tenths=900,
        expected=Decimal("77.0"),
        median=median,
        p10=Decimal("60.0"),
        p90=Decimal("90.0"),
        objective=Decimal("77.0"),
        legality_verified=True,
        explanations_json='["balanced fixture"]',
    )
    session.add(lineup)
    session.flush()
    return lineup


def _season(session: Session) -> Season:
    season = session.query(Season).filter_by(year=2026).one_or_none()
    if season is None:
        season = Season(year=2026)
        session.add(season)
        session.flush()
    return season


def _event(session: Session, season: Season) -> Event:
    event = session.query(Event).filter_by(season_id=season.id, round_number=13).one_or_none()
    if event is None:
        event = Event(season_id=season.id, round_number=13, name="Italian Grand Prix")
        session.add(event)
        session.flush()
    return event


def _assets(session: Session, season: Season) -> tuple[AssetRecord, ...]:
    existing = tuple(session.query(AssetRecord).order_by(AssetRecord.id).all())
    if existing:
        return existing
    assets = tuple(
        AssetRecord(
            season_id=season.id,
            kind="driver" if index < 5 else "constructor",
            name=f"Asset {index + 1}",
            team_name=f"Team {index + 1}",
        )
        for index in range(7)
    )
    session.add_all(assets)
    session.flush()
    return assets


def _final_snapshot(
    session: Session,
    event: Event,
    assets: tuple[AssetRecord, ...],
) -> None:
    source = SourceSnapshot(
        season_id=event.season_id,
        event_id=event.id,
        source_url="https://example.test/final",
        fetched_at=datetime(2026, 9, 7, 18, tzinfo=UTC),
        timestamp_precision="second",
        content_hash="final".ljust(64, "0"),
        snapshot_phase="final",
        raw_content="{}",
        parse_status="complete",
        confidence="verified_public",
    )
    session.add(source)
    session.flush()
    session.add_all(
        AssetSnapshot(
            source_snapshot_id=source.id,
            asset_id=asset.id,
            event_id=event.id,
            price_tenths=100,
            season_points=100,
            selection_percent=Decimal("10.0"),
            round_change_tenths=0,
            round_points=10,
        )
        for asset in assets
    )

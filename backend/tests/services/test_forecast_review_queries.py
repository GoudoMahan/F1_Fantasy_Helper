from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.forecasting.models import ForecastStrategy
from app.persistence.models import AssetRecord, AssetSnapshot
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
)
from app.services.forecast_review_queries import ForecastReviewQueryService
from tests.services.forecast_review_fixtures import (
    SavedRecommendationFixture,
    insert_backtest_history,
    insert_recommendation_review_fixture,
)


def test_reviews_return_waiting_saved_recommendation_before_final_snapshot(
    session: Session,
) -> None:
    saved = seed_recommendation_review_fixture(session, with_final_snapshot=False)

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    assert result.saved_recommendations[0].run_id == saved.run_id
    assert result.saved_recommendations[0].status == "waiting_for_results"
    assert result.saved_recommendations[0].lineups[0].median == 76.5


def test_reviews_preserve_missing_median_for_legacy_saved_recommendation(
    session: Session,
) -> None:
    # Arrange
    insert_recommendation_review_fixture(session, median=None)

    # Act
    result = ForecastReviewQueryService(session, _clock).get(
        ForecastStrategy.BALANCED,
        limit=5,
    )

    # Assert
    assert result.saved_recommendations[0].lineups[0].median is None


def test_reviews_compute_plain_actual_total_after_complete_final_snapshot(
    session: Session,
) -> None:
    saved = seed_recommendation_review_fixture(session, with_final_snapshot=True)

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    recommendation = result.saved_recommendations[0]
    lineup = recommendation.lineups[0]
    assert recommendation.run_id == saved.run_id
    assert recommendation.status == "completed"
    assert len(lineup.assets) == 7
    assert lineup.actual_points == sum(item.actual_points for item in lineup.assets)
    assert lineup.actual_points == 70
    assert lineup.score_basis == "plain_no_boost_chip_or_transfer_penalty"


def test_reviews_keep_incomplete_saved_lineup_waiting_even_when_every_saved_asset_scored(
    session: Session,
) -> None:
    saved = seed_recommendation_review_fixture(session, with_final_snapshot=True)
    lineup = (
        session.query(RecommendationLineupRecord)
        .filter_by(recommendation_run_id=saved.run_id)
        .one()
    )
    missing = session.query(RecommendationLineupAssetRecord).filter_by(lineup_id=lineup.id).first()
    assert missing is not None
    session.delete(missing)
    session.commit()

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    recommendation = result.saved_recommendations[0]
    assert recommendation.status == "waiting_for_results"
    assert all(item.actual_points is None for item in recommendation.lineups[0].assets)


def test_reviews_keep_wrong_asset_composition_waiting_when_all_seven_assets_scored(
    session: Session,
) -> None:
    seed_recommendation_review_fixture(session, with_final_snapshot=True)
    saved_asset = (
        session.query(RecommendationLineupAssetRecord)
        .filter_by(asset_kind="driver")
        .order_by(RecommendationLineupAssetRecord.id)
        .first()
    )
    assert saved_asset is not None
    asset = session.get(AssetRecord, saved_asset.asset_id)
    assert asset is not None
    saved_asset.asset_kind = "constructor"
    saved_asset.slot_index = 99
    asset.kind = "constructor"
    session.commit()

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    recommendation = result.saved_recommendations[0]
    assert recommendation.status == "waiting_for_results"
    assert all(item.actual_points is None for item in recommendation.lineups[0].assets)


def test_reviews_keep_saved_and_linked_asset_kind_mismatch_waiting(session: Session) -> None:
    seed_recommendation_review_fixture(session, with_final_snapshot=True)
    saved_assets = session.query(RecommendationLineupAssetRecord).all()
    saved_driver = next(item for item in saved_assets if item.asset_kind == "driver")
    saved_constructor = next(item for item in saved_assets if item.asset_kind == "constructor")
    linked_driver = session.get(AssetRecord, saved_driver.asset_id)
    linked_constructor = session.get(AssetRecord, saved_constructor.asset_id)
    assert linked_driver is not None
    assert linked_constructor is not None
    linked_driver.kind = "constructor"
    linked_constructor.kind = "driver"
    session.commit()

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    recommendation = result.saved_recommendations[0]
    assert recommendation.status == "waiting_for_results"
    assert all(item.actual_points is None for item in recommendation.lineups[0].assets)


def test_reviews_keep_partial_final_snapshot_waiting(session: Session) -> None:
    seed_recommendation_review_fixture(session, with_final_snapshot=True)
    missing = session.query(AssetSnapshot).first()
    assert missing is not None
    session.delete(missing)
    session.commit()

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    recommendation = result.saved_recommendations[0]
    assert recommendation.status == "waiting_for_results"
    assert all(item.actual_points is None for item in recommendation.lineups[0].assets)


def test_reviews_restore_sqlite_naive_generation_time_to_utc(session: Session) -> None:
    seed_recommendation_review_fixture(session)
    session.expunge_all()

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    generated_at = result.saved_recommendations[0].generated_at
    assert generated_at.tzinfo is UTC
    assert generated_at.utcoffset() == timedelta(0)


def test_reviews_keep_multiple_real_generation_records_in_reverse_time_order(
    session: Session,
) -> None:
    older = seed_recommendation_review_fixture(session, generated_minute=1)
    newer = seed_recommendation_review_fixture(session, generated_minute=2)

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    assert [item.run_id for item in result.saved_recommendations] == [
        newer.run_id,
        older.run_id,
    ]


def test_reviews_do_not_fabricate_historical_recommendations(session: Session) -> None:
    seed_backtest_history(session)

    result = ForecastReviewQueryService(session, _clock).get(ForecastStrategy.BALANCED, limit=5)

    assert result.backtest_rounds
    assert result.saved_recommendations == ()


def seed_recommendation_review_fixture(
    session: Session,
    *,
    with_final_snapshot: bool = False,
    generated_minute: int = 1,
) -> SavedRecommendationFixture:
    return insert_recommendation_review_fixture(
        session,
        with_final_snapshot=with_final_snapshot,
        generated_minute=generated_minute,
    )


def seed_backtest_history(session: Session) -> None:
    insert_backtest_history(session)


def _clock() -> datetime:
    return datetime(2026, 9, 8, 12, tzinfo=UTC)

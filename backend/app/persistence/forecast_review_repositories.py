from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.persistence.forecast_models import (
    ForecastPredictionRecord,
    ForecastReviewRecord,
    ForecastRunRecord,
)
from app.persistence.models import AssetSnapshot, SourceSnapshot


@dataclass(frozen=True, kw_only=True)
class ForecastReviewSummary:
    reviewed_count: int


class ForecastReviewRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def review_completed(self, reviewed_at: datetime) -> ForecastReviewSummary:
        latest = self._latest_unreviewed_actuals()
        if not latest:
            return ForecastReviewSummary(reviewed_count=0)
        try:
            self._session.add_all(
                _review(prediction, actual, reviewed_at)
                for prediction, actual in latest.values()
            )
            self._session.commit()
            return ForecastReviewSummary(reviewed_count=len(latest))
        except Exception:
            self._session.rollback()
            raise

    def _latest_unreviewed_actuals(
        self,
    ) -> dict[int, tuple[ForecastPredictionRecord, int]]:
        rows = self._session.execute(_unreviewed_statement()).all()
        return {
            prediction.id: (prediction, value.round_points)
            for prediction, value, _source in rows
        }


def _unreviewed_statement():
    return (
        select(ForecastPredictionRecord, AssetSnapshot, SourceSnapshot)
        .join(ForecastRunRecord, ForecastPredictionRecord.run_id == ForecastRunRecord.id)
        .join(
            AssetSnapshot,
            and_(
                AssetSnapshot.event_id == ForecastRunRecord.event_id,
                AssetSnapshot.asset_id == ForecastPredictionRecord.asset_id,
            ),
        )
        .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
        .outerjoin(
            ForecastReviewRecord,
            ForecastReviewRecord.prediction_id == ForecastPredictionRecord.id,
        )
        .where(
            ForecastReviewRecord.id.is_(None),
            AssetSnapshot.round_points.is_not(None),
            SourceSnapshot.snapshot_phase == "final",
        )
        .order_by(SourceSnapshot.fetched_at)
    )


def _review(
    prediction: ForecastPredictionRecord,
    actual_points: int,
    reviewed_at: datetime,
) -> ForecastReviewRecord:
    actual = Decimal(actual_points)
    return ForecastReviewRecord(
        prediction_id=prediction.id,
        actual_points=actual_points,
        error=prediction.expected - actual,
        within_interval=prediction.p10 <= actual <= prediction.p90,
        reviewed_at=reviewed_at,
    )

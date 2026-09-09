from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.domain.assets import DataConfidence
from app.forecasting.backtest import BacktestRoundDetail
from app.forecasting.models import ForecastStrategy
from app.persistence.asset_queries import SourceRow
from app.persistence.backtest_summary_repositories import round_details_from_json
from app.persistence.forecast_models import ForecastRunRecord
from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
    RecommendationRunRecord,
)
from app.services.assets import SourceStatus, build_source_status
from app.services.backtest_cache_queries import BacktestCacheQuery, BacktestCacheSelection
from app.services.forecast_review_mapping import (
    LineupAssetRows,
    LineupRow,
    SavedReviewInput,
    saved_recommendation_review,
)
from app.services.forecast_review_models import (
    ForecastReviewCollection,
    SavedRecommendationReview,
)


@dataclass(frozen=True, kw_only=True)
class _SavedRunRow:
    recommendation: RecommendationRunRecord
    forecast: ForecastRunRecord
    event: Event


class ForecastReviewQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._session = session
        self._clock = clock

    def get(self, strategy: ForecastStrategy, limit: int = 5) -> ForecastReviewCollection:
        if not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        saved = tuple(self._saved_review(row) for row in self._saved_runs(strategy, limit))
        backtest = BacktestCacheQuery(self._session).select(strategy)
        return ForecastReviewCollection(
            backtest_rounds=self._backtest_rounds(backtest, limit),
            backtest_stale=backtest.stale,
            backtest_generated_at=(
                _utc(backtest.record.generated_at) if backtest.record is not None else None
            ),
            backtest_through_round=(
                backtest.record.through_round if backtest.record is not None else None
            ),
            backtest_input_fingerprint=(
                backtest.record.input_fingerprint if backtest.record is not None else None
            ),
            saved_recommendations=saved,
            source=self._latest_source_status(),
        )

    def _backtest_rounds(
        self, selection: BacktestCacheSelection, limit: int
    ) -> tuple[BacktestRoundDetail, ...]:
        record = selection.record
        if record is None:
            return ()
        details = round_details_from_json(record.round_details_json)
        return tuple(sorted(details, key=lambda item: item.target_round, reverse=True)[:limit])

    def _saved_runs(self, strategy: ForecastStrategy, limit: int) -> tuple[_SavedRunRow, ...]:
        rows = self._session.execute(
            select(RecommendationRunRecord, ForecastRunRecord, Event)
            .join(
                ForecastRunRecord, RecommendationRunRecord.forecast_run_id == ForecastRunRecord.id
            )
            .join(Event, ForecastRunRecord.event_id == Event.id)
            .where(RecommendationRunRecord.strategy == strategy.value)
            .order_by(desc(RecommendationRunRecord.generated_at), desc(RecommendationRunRecord.id))
            .limit(limit)
        ).all()
        return tuple(
            _SavedRunRow(recommendation=row[0], forecast=row[1], event=row[2]) for row in rows
        )

    def _saved_review(self, row: _SavedRunRow) -> SavedRecommendationReview:
        lineups = self._lineups(row.recommendation.id)
        asset_ids = tuple({saved.asset_id for _, assets in lineups for saved, _ in assets})
        actuals = self._actual_points(row.event.id, asset_ids)
        return saved_recommendation_review(
            SavedReviewInput(
                recommendation=row.recommendation,
                forecast=row.forecast,
                event=row.event,
                lineups=lineups,
                actuals=actuals,
            )
        )

    def _lineups(self, run_id: int) -> tuple[LineupRow, ...]:
        lineups = self._session.scalars(
            select(RecommendationLineupRecord)
            .where(RecommendationLineupRecord.recommendation_run_id == run_id)
            .order_by(RecommendationLineupRecord.rank)
        ).all()
        return tuple((lineup, self._lineup_assets(lineup.id)) for lineup in lineups)

    def _lineup_assets(self, lineup_id: int) -> LineupAssetRows:
        rows = self._session.execute(
            select(RecommendationLineupAssetRecord, AssetRecord)
            .join(AssetRecord, RecommendationLineupAssetRecord.asset_id == AssetRecord.id)
            .where(RecommendationLineupAssetRecord.lineup_id == lineup_id)
            .order_by(
                RecommendationLineupAssetRecord.asset_kind,
                RecommendationLineupAssetRecord.slot_index,
            )
        ).all()
        return tuple((row[0], row[1]) for row in rows)

    def _actual_points(self, event_id: int, asset_ids: tuple[int, ...]) -> dict[int, int]:
        source = self._latest_final_source(event_id)
        if source is None or not asset_ids:
            return {}
        rows = self._session.execute(
            select(AssetSnapshot.asset_id, AssetSnapshot.round_points).where(
                AssetSnapshot.source_snapshot_id == source.id,
                AssetSnapshot.asset_id.in_(asset_ids),
                AssetSnapshot.round_points.is_not(None),
            )
        ).all()
        return {asset_id: round_points for asset_id, round_points in rows}

    def _latest_final_source(self, event_id: int) -> SourceSnapshot | None:
        return self._session.scalar(
            select(SourceSnapshot)
            .where(
                SourceSnapshot.event_id == event_id,
                SourceSnapshot.snapshot_phase == "final",
                SourceSnapshot.parse_status == "complete",
            )
            .order_by(desc(SourceSnapshot.fetched_at), desc(SourceSnapshot.id))
            .limit(1)
        )

    def _latest_source_status(self) -> SourceStatus | None:
        source = self._session.execute(
            select(SourceSnapshot, Event)
            .join(Event, SourceSnapshot.event_id == Event.id)
            .where(
                SourceSnapshot.snapshot_phase == "final", SourceSnapshot.parse_status == "complete"
            )
            .order_by(
                desc(Event.round_number), desc(SourceSnapshot.fetched_at), desc(SourceSnapshot.id)
            )
            .limit(1)
        ).first()
        if source is None:
            return None
        snapshot, event = source
        return build_source_status(
            SourceRow(
                id=snapshot.id,
                url=snapshot.source_url,
                fetched_at=snapshot.fetched_at,
                confidence=DataConfidence(snapshot.confidence),
                round_number=event.round_number,
                event_name=event.name,
            ),
            self._clock,
        )


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=value.tzinfo or UTC)

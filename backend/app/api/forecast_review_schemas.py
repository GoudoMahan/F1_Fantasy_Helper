from datetime import datetime
from typing import Literal

from app.api.forecast_schemas import BacktestRoundDetailSchema, backtest_round_detail_schema
from app.api.schemas import ApiModel, SourceSchema
from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.services.forecast_review_models import (
    ForecastReviewCollection,
    RecommendationAssetContribution,
    RecommendationLineupReview,
    SavedRecommendationReview,
)


class RecommendationAssetContributionSchema(ApiModel):
    asset_id: int
    name: str
    kind: AssetKind
    slot_index: int
    price_tenths: int
    expected: float
    p10: float
    p90: float
    actual_points: int | None


class RecommendationLineupReviewSchema(ApiModel):
    rank: int
    total_cost_tenths: int
    expected: float
    p10: float
    median: float | None
    p90: float
    objective: float
    legality_verified: bool
    explanations: tuple[str, ...]
    actual_points: int | None
    error: float | None
    score_basis: str
    assets: tuple[RecommendationAssetContributionSchema, ...]


class SavedRecommendationReviewSchema(ApiModel):
    run_id: int
    target_round: int
    event_name: str
    generated_at: datetime
    strategy: ForecastStrategy
    model_version: str
    budget_tenths: int
    locked_asset_ids: tuple[int, ...]
    excluded_asset_ids: tuple[int, ...]
    constraints_fingerprint: str
    status: Literal["waiting_for_results", "completed"]
    lineups: tuple[RecommendationLineupReviewSchema, ...]


class ForecastReviewCollectionSchema(ApiModel):
    backtest_rounds: tuple[BacktestRoundDetailSchema, ...]
    backtest_stale: bool
    backtest_generated_at: datetime | None
    backtest_through_round: int | None
    backtest_input_fingerprint: str | None
    saved_recommendations: tuple[SavedRecommendationReviewSchema, ...]
    source: SourceSchema | None


def forecast_review_collection_schema(
    value: ForecastReviewCollection,
) -> ForecastReviewCollectionSchema:
    return ForecastReviewCollectionSchema(
        backtest_rounds=tuple(backtest_round_detail_schema(item) for item in value.backtest_rounds),
        backtest_stale=value.backtest_stale,
        backtest_generated_at=value.backtest_generated_at,
        backtest_through_round=value.backtest_through_round,
        backtest_input_fingerprint=value.backtest_input_fingerprint,
        saved_recommendations=tuple(
            _saved_recommendation_schema(item) for item in value.saved_recommendations
        ),
        source=SourceSchema.model_validate(value.source) if value.source else None,
    )


def _saved_recommendation_schema(
    value: SavedRecommendationReview,
) -> SavedRecommendationReviewSchema:
    return SavedRecommendationReviewSchema(
        run_id=value.run_id,
        target_round=value.target_round,
        event_name=value.event_name,
        generated_at=value.generated_at,
        strategy=value.strategy,
        model_version=value.model_version,
        budget_tenths=value.budget_tenths,
        locked_asset_ids=value.locked_asset_ids,
        excluded_asset_ids=value.excluded_asset_ids,
        constraints_fingerprint=value.constraints_fingerprint,
        status=value.status,
        lineups=tuple(_lineup_review_schema(item) for item in value.lineups),
    )


def _lineup_review_schema(
    value: RecommendationLineupReview,
) -> RecommendationLineupReviewSchema:
    return RecommendationLineupReviewSchema(
        rank=value.rank,
        total_cost_tenths=value.total_cost_tenths,
        expected=value.expected,
        p10=value.p10,
        median=value.median,
        p90=value.p90,
        objective=value.objective,
        legality_verified=value.legality_verified,
        explanations=value.explanations,
        actual_points=value.actual_points,
        error=value.error,
        score_basis=value.score_basis,
        assets=tuple(_asset_contribution_schema(item) for item in value.assets),
    )


def _asset_contribution_schema(
    value: RecommendationAssetContribution,
) -> RecommendationAssetContributionSchema:
    return RecommendationAssetContributionSchema.model_validate(value)

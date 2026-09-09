import json
from dataclasses import dataclass
from datetime import UTC, datetime

from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.persistence.forecast_models import ForecastRunRecord
from app.persistence.models import AssetRecord, Event
from app.persistence.recommendation_models import (
    RecommendationLineupAssetRecord,
    RecommendationLineupRecord,
    RecommendationRunRecord,
)
from app.services.forecast_review_models import (
    RecommendationAssetContribution,
    RecommendationLineupReview,
    SavedRecommendationReview,
)

SCORE_BASIS = "plain_no_boost_chip_or_transfer_penalty"
LineupAssetRows = tuple[tuple[RecommendationLineupAssetRecord, AssetRecord], ...]
LineupRow = tuple[RecommendationLineupRecord, LineupAssetRows]


@dataclass(frozen=True, kw_only=True)
class SavedReviewInput:
    recommendation: RecommendationRunRecord
    forecast: ForecastRunRecord
    event: Event
    lineups: tuple[LineupRow, ...]
    actuals: dict[int, int]


def saved_recommendation_review(value: SavedReviewInput) -> SavedRecommendationReview:
    completed = _is_complete(value.lineups, value.actuals)
    recommendation = value.recommendation
    return SavedRecommendationReview(
        run_id=recommendation.id,
        target_round=value.event.round_number,
        event_name=value.event.name,
        generated_at=_as_utc(recommendation.generated_at),
        strategy=ForecastStrategy(recommendation.strategy),
        model_version=value.forecast.model_version,
        budget_tenths=recommendation.budget_tenths,
        locked_asset_ids=tuple(json.loads(recommendation.locked_asset_ids_json)),
        excluded_asset_ids=tuple(json.loads(recommendation.excluded_asset_ids_json)),
        constraints_fingerprint=recommendation.constraints_fingerprint,
        status="completed" if completed else "waiting_for_results",
        lineups=tuple(
            _lineup_review(lineup, assets, value.actuals if completed else {})
            for lineup, assets in value.lineups
        ),
    )


def _lineup_review(
    lineup: RecommendationLineupRecord,
    assets: LineupAssetRows,
    actuals: dict[int, int],
) -> RecommendationLineupReview:
    contributions = tuple(_asset_contribution(saved, asset, actuals) for saved, asset in assets)
    actual_points = sum(actuals[saved.asset_id] for saved, _ in assets) if actuals else None
    expected = float(lineup.expected)
    return RecommendationLineupReview(
        rank=lineup.rank,
        total_cost_tenths=lineup.total_cost_tenths,
        expected=expected,
        p10=float(lineup.p10),
        median=float(lineup.median) if lineup.median is not None else None,
        p90=float(lineup.p90),
        objective=float(lineup.objective),
        legality_verified=lineup.legality_verified,
        explanations=tuple(json.loads(lineup.explanations_json)),
        actual_points=actual_points,
        error=round(expected - actual_points, 4) if actual_points is not None else None,
        score_basis=SCORE_BASIS,
        assets=contributions,
    )


def _is_complete(lineups: tuple[LineupRow, ...], actuals: dict[int, int]) -> bool:
    return bool(lineups) and all(
        _has_required_composition(assets) and all(saved.asset_id in actuals for saved, _ in assets)
        for _, assets in lineups
    )


def _has_required_composition(assets: LineupAssetRows) -> bool:
    if any(saved.asset_kind != asset.kind for saved, asset in assets):
        return False
    kinds = tuple(saved.asset_kind for saved, _ in assets)
    return kinds.count(AssetKind.DRIVER) == 5 and kinds.count(AssetKind.CONSTRUCTOR) == 2


def _asset_contribution(
    saved: RecommendationLineupAssetRecord,
    asset: AssetRecord,
    actuals: dict[int, int],
) -> RecommendationAssetContribution:
    return RecommendationAssetContribution(
        asset_id=saved.asset_id,
        name=asset.name,
        kind=AssetKind(saved.asset_kind),
        slot_index=saved.slot_index,
        price_tenths=saved.price_tenths,
        expected=float(saved.expected),
        p10=float(saved.p10),
        p90=float(saved.p90),
        actual_points=actuals.get(saved.asset_id),
    )


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)

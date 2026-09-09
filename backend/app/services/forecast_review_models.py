from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.domain.assets import AssetKind
from app.forecasting.backtest import BacktestRoundDetail
from app.forecasting.models import ForecastStrategy
from app.services.assets import SourceStatus


@dataclass(frozen=True, kw_only=True)
class RecommendationAssetContribution:
    asset_id: int
    name: str
    kind: AssetKind
    slot_index: int
    price_tenths: int
    expected: float
    p10: float
    p90: float
    actual_points: int | None


@dataclass(frozen=True, kw_only=True)
class RecommendationLineupReview:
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
    assets: tuple[RecommendationAssetContribution, ...]


@dataclass(frozen=True, kw_only=True)
class SavedRecommendationReview:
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
    lineups: tuple[RecommendationLineupReview, ...]


@dataclass(frozen=True, kw_only=True)
class ForecastReviewCollection:
    backtest_rounds: tuple[BacktestRoundDetail, ...]
    backtest_stale: bool
    backtest_generated_at: datetime | None
    backtest_through_round: int | None
    backtest_input_fingerprint: str | None
    saved_recommendations: tuple[SavedRecommendationReview, ...]
    source: SourceStatus | None

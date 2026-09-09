from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.schemas import ApiModel, SourceSchema
from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.services.recommendations import RecommendationSet


class OptimizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    strategy: ForecastStrategy = ForecastStrategy.BALANCED
    budgetTenths: int = Field(default=1000, ge=1, le=1000)
    lockedIds: tuple[int, ...] = ()
    excludedIds: tuple[int, ...] = ()

    @model_validator(mode="after")
    def validate_selections(self) -> "OptimizeRequest":
        if len(self.lockedIds) != len(set(self.lockedIds)):
            raise ValueError("lockedIds must be unique")
        if len(self.excludedIds) != len(set(self.excludedIds)):
            raise ValueError("excludedIds must be unique")
        if set(self.lockedIds).intersection(self.excludedIds):
            raise ValueError("an asset cannot be both locked and excluded")
        return self


class RecommendedAssetSchema(ApiModel):
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    expected: float
    p10: float
    p90: float


class LineupRecommendationSchema(ApiModel):
    drivers: tuple[RecommendedAssetSchema, ...]
    constructors: tuple[RecommendedAssetSchema, ...]
    total_cost_tenths: int
    expected: float
    p10: float
    median: float
    p90: float
    objective: float
    explanations: tuple[str, ...]
    legality_verified: bool


class RecommendationSetSchema(ApiModel):
    target_round: int
    event_name: str
    generated_at: datetime
    model_version: str
    strategy: ForecastStrategy
    lineups: tuple[LineupRecommendationSchema, ...]
    source: SourceSchema
    recommendation_run_id: int
    reused: bool


def recommendation_set_schema(value: RecommendationSet) -> RecommendationSetSchema:
    return RecommendationSetSchema.model_validate(value)

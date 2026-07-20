from datetime import datetime
from typing import Literal

from app.api.schemas import ApiModel, SourceSchema
from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.services.forecasting import ForecastCollection, ForecastView


class ExplanationSchema(ApiModel):
    code: str
    label: str
    impact: float


class PriceDirectionSchema(ApiModel):
    up_probability: float
    stay_probability: float
    down_probability: float
    confidence: Literal["low", "medium", "high"]


class ForecastItemSchema(ApiModel):
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    expected: float
    median: float
    p10: float
    p90: float
    volatility: float
    negative_probability: float
    upside_probability: float
    confidence: Literal["low", "medium", "high"]
    explanations: tuple[ExplanationSchema, ...]
    price_direction: PriceDirectionSchema


class ForecastCollectionSchema(ApiModel):
    target_round: int
    event_name: str
    generated_at: datetime
    model_version: str
    seed: int
    strategy: ForecastStrategy
    drivers: tuple[ForecastItemSchema, ...]
    constructors: tuple[ForecastItemSchema, ...]
    source: SourceSchema


def forecast_collection_schema(value: ForecastCollection) -> ForecastCollectionSchema:
    return ForecastCollectionSchema(
        target_round=value.target_round,
        event_name=value.event_name,
        generated_at=value.generated_at,
        model_version=value.model_version,
        seed=value.seed,
        strategy=value.strategy,
        drivers=tuple(_forecast_schema(item) for item in value.drivers),
        constructors=tuple(_forecast_schema(item) for item in value.constructors),
        source=SourceSchema.model_validate(value.source),
    )


def _forecast_schema(value: ForecastView) -> ForecastItemSchema:
    forecast = value.forecast
    return ForecastItemSchema(
        asset_id=forecast.asset_id,
        name=forecast.name,
        kind=forecast.kind,
        price_tenths=forecast.price_tenths,
        expected=forecast.expected,
        median=forecast.median,
        p10=forecast.p10,
        p90=forecast.p90,
        volatility=forecast.volatility,
        negative_probability=forecast.negative_probability,
        upside_probability=forecast.upside_probability,
        confidence=forecast.confidence,
        explanations=tuple(
            ExplanationSchema.model_validate(item) for item in forecast.explanations
        ),
        price_direction=PriceDirectionSchema.model_validate(value.price_direction),
    )

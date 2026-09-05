from datetime import datetime
from typing import Literal

from app.api.schemas import ApiModel, SourceSchema
from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.services.backtesting import BacktestReport
from app.services.forecast_generation import ForecastGenerationResult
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
    lock_session: Literal["qualifying", "sprint"]
    lock_at: datetime
    is_locked: bool
    generated_at: datetime
    model_version: str
    seed: int
    strategy: ForecastStrategy
    input_snapshot_ids: tuple[int, ...]
    drivers: tuple[ForecastItemSchema, ...]
    constructors: tuple[ForecastItemSchema, ...]
    source: SourceSchema


class ForecastGenerationSchema(ApiModel):
    run_id: int
    reused: bool
    forecast: ForecastCollectionSchema


class BacktestSchema(ApiModel):
    observation_count: int
    mae: float
    bias: float
    interval_coverage: float
    target_rounds: tuple[int, ...]
    latest_bias_direction: str
    generated_at: datetime
    through_round: int
    stale: bool
    input_fingerprint: str


def forecast_collection_schema(value: ForecastCollection) -> ForecastCollectionSchema:
    return ForecastCollectionSchema(
        target_round=value.target_round,
        event_name=value.event_name,
        lock_session=value.lock_session,
        lock_at=value.lock_at,
        is_locked=value.is_locked,
        generated_at=value.generated_at,
        model_version=value.model_version,
        seed=value.seed,
        strategy=value.strategy,
        input_snapshot_ids=value.input_snapshot_ids,
        drivers=tuple(_forecast_schema(item) for item in value.drivers),
        constructors=tuple(_forecast_schema(item) for item in value.constructors),
        source=SourceSchema.model_validate(value.source),
    )


def forecast_generation_schema(value: ForecastGenerationResult) -> ForecastGenerationSchema:
    return ForecastGenerationSchema(
        run_id=value.run_id,
        reused=value.reused,
        forecast=forecast_collection_schema(value.forecast),
    )


def backtest_schema(value: BacktestReport) -> BacktestSchema:
    return BacktestSchema(
        observation_count=value.result.observation_count,
        mae=value.result.mae,
        bias=value.result.bias,
        interval_coverage=value.result.interval_coverage,
        target_rounds=value.target_rounds,
        latest_bias_direction=value.latest_bias_direction,
        generated_at=value.generated_at,
        through_round=value.through_round,
        stale=value.stale,
        input_fingerprint=value.input_fingerprint,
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

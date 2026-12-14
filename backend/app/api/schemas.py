from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.analytics.metrics import AssetMetricStatus
from app.domain.assets import AssetKind, DataConfidence
from app.services.assets import AssetCollection, AssetDetail, AssetView
from app.services.season import EventCollection, SeasonStatus


def _to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=_to_camel,
        populate_by_name=True,
        from_attributes=True,
        extra="forbid",
    )


class SourceSchema(ApiModel):
    url: str
    fetched_at: datetime
    confidence: DataConfidence
    parser_version: str
    is_stale: bool


class MetricsSchema(ApiModel):
    status: AssetMetricStatus
    latest_round: int | None
    latest_price_tenths: int | None
    latest_season_points: int | None
    round_points_delta: int | None
    round_price_delta_tenths: int | None
    rolling_three_points_mean: float | None
    rolling_three_points_stddev: float | None
    points_per_million: float | None


class AssetItemSchema(ApiModel):
    id: int
    name: str
    kind: AssetKind
    team_name: str
    price_tenths: int
    season_points: int
    selection_percent: float | None
    round_change_tenths: int
    metrics: MetricsSchema


class AssetHistorySchema(ApiModel):
    round_number: int
    event_name: str
    price_tenths: int
    season_points: int
    selection_percent: float | None
    round_change_tenths: int


class AssetCollectionSchema(ApiModel):
    items: tuple[AssetItemSchema, ...]
    source: SourceSchema | None


class AssetDetailSchema(AssetItemSchema):
    history: tuple[AssetHistorySchema, ...]
    source: SourceSchema


class SeasonStatusSchema(ApiModel):
    season: int
    latest_round: int | None
    event_name: str | None
    driver_count: int
    constructor_count: int
    source: SourceSchema | None


class EventSchema(ApiModel):
    round_number: int
    event_name: str
    record_count: int
    fetched_at: datetime


class EventCollectionSchema(ApiModel):
    items: tuple[EventSchema, ...]
    source: SourceSchema | None


def collection_schema(collection: AssetCollection) -> AssetCollectionSchema:
    return AssetCollectionSchema(
        items=tuple(_item_schema(item) for item in collection.items),
        source=SourceSchema.model_validate(collection.source, from_attributes=True)
        if collection.source
        else None,
    )


def detail_schema(detail: AssetDetail) -> AssetDetailSchema:
    item = _item_schema(detail.asset)
    return AssetDetailSchema(
        **item.model_dump(),
        history=tuple(
            AssetHistorySchema.model_validate(point, from_attributes=True)
            for point in detail.history
        ),
        source=SourceSchema.model_validate(detail.source, from_attributes=True),
    )


def _item_schema(item: AssetView) -> AssetItemSchema:
    return AssetItemSchema(
        id=item.id,
        name=item.name,
        kind=item.kind,
        team_name=item.team_name,
        price_tenths=item.price_tenths,
        season_points=item.season_points,
        selection_percent=(
            float(item.selection_percent) if item.selection_percent is not None else None
        ),
        round_change_tenths=item.round_change_tenths,
        metrics=MetricsSchema.model_validate(item.metrics, from_attributes=True),
    )


def season_status_schema(value: SeasonStatus) -> SeasonStatusSchema:
    return SeasonStatusSchema.model_validate(value, from_attributes=True)


def event_collection_schema(value: EventCollection) -> EventCollectionSchema:
    return EventCollectionSchema.model_validate(value, from_attributes=True)

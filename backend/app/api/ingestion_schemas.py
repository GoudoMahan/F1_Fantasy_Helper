from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domain.assets import SnapshotPhase
from app.services.data_status import DataCoverageStatus, EventLifecycle
from app.services.ingestion import IngestionStatus
from app.services.official_round_refresh import OfficialRoundRefreshResult


def _to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class IngestionApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=_to_camel,
        populate_by_name=True,
        from_attributes=True,
        extra="forbid",
    )


class NextEventStatusSchema(IngestionApiModel):
    round_number: int
    event_name: str
    race_date: date
    lock_session: Literal["qualifying", "sprint"]
    lock_at: datetime


class EventCoverageSchema(IngestionApiModel):
    round_number: int
    event_name: str
    start_date: date
    race_date: date
    lock_session: Literal["qualifying", "sprint"]
    lock_at: datetime
    lifecycle: EventLifecycle
    can_refresh: bool
    fantasy_phase: SnapshotPhase | None
    fantasy_fetched_at: datetime | None
    latest_attempt_status: Literal["complete", "rejected"] | None
    latest_attempt_at: datetime | None
    has_race_result: bool
    has_score_breakdown: bool


class DataCoverageStatusSchema(IngestionApiModel):
    season: int
    checked_at: datetime
    next_event: NextEventStatusSchema | None
    events: tuple[EventCoverageSchema, ...]


class OfficialRoundRefreshSchema(IngestionApiModel):
    round_number: int
    event_name: str
    fantasy_status: IngestionStatus
    fantasy_snapshot_id: int | None
    result_session_count: int
    score_row_count: int
    errors: tuple[str, ...]


def data_status_schema(value: DataCoverageStatus) -> DataCoverageStatusSchema:
    return DataCoverageStatusSchema.model_validate(value, from_attributes=True)


def official_refresh_schema(value: OfficialRoundRefreshResult) -> OfficialRoundRefreshSchema:
    return OfficialRoundRefreshSchema.model_validate(value, from_attributes=True)

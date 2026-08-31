from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas import ApiModel

RunStatus = Literal["running", "waiting", "retrying", "succeeded", "failed", "skipped"]
ErrorKind = Literal["network", "incomplete", "validation", "configuration", "internal"]
Trigger = Literal["scheduled", "manual", "retry"]


class SeasonRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season: int = Field(ge=2023, le=2100)
    trigger: Trigger = "manual"


class SeasonRunStepSchema(ApiModel):
    round_number: int
    step_name: str
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    error_kind: ErrorKind | None
    retry_count: int
    next_retry_at: datetime | None


class SeasonRunSchema(ApiModel):
    id: int
    season: int
    round_number: int | None
    status: RunStatus
    trigger: Trigger
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    retry_count: int
    next_retry_at: datetime | None
    steps: tuple[SeasonRunStepSchema, ...]


class SeasonRunPageSchema(ApiModel):
    items: tuple[SeasonRunSchema, ...]
    total: int

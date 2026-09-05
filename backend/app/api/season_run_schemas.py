from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict

from app.api.schemas import ApiModel

RunStatus = Literal["running", "waiting", "retrying", "succeeded", "failed", "skipped"]
ErrorKind = Literal["network", "incomplete", "validation", "configuration", "internal"]
Trigger = Literal["scheduled", "manual", "retry"]
SUPPORTED_SEASON = 2026
PUBLIC_ERRORS = frozenset(
    {
        "官方数据源暂时无法连接，请稍后重试。",
        "官方数据尚未完整发布，保留最后有效数据。",
        "数据未通过格式或完整性校验，未覆盖有效结果。",
        "赛季或数据源配置不可用，请检查本地配置。",
        "运行发生内部错误，请检查本地日志。",
    }
)


def _public_error(value: str | None) -> str | None:
    if value is None or value in PUBLIC_ERRORS:
        return value
    return "运行发生内部错误，请检查本地日志。"


PublicRunError = Annotated[str | None, AfterValidator(_public_error)]


class SeasonRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season: Literal[2026]
    trigger: Trigger = "manual"


class SeasonRunStepSchema(ApiModel):
    round_number: int
    step_name: str
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    error: PublicRunError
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
    error: PublicRunError
    retry_count: int
    next_retry_at: datetime | None
    steps: tuple[SeasonRunStepSchema, ...]


class SeasonRunPageSchema(ApiModel):
    items: tuple[SeasonRunSchema, ...]
    total: int

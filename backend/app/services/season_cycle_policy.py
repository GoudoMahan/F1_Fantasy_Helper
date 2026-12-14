from collections.abc import Callable
from dataclasses import dataclass

import httpx

from app.services.official_results import IncompleteOfficialResultsError

STEP_NAMES = (
    "fantasy_snapshot",
    "official_results",
    "score_breakdown",
    "forecast_review",
    "backtest_cache",
    "next_forecasts",
)
RETRY_DELAYS = (5, 15, 45)


class SeasonCycleConflict(RuntimeError):
    pass


class SkipCycleStep(Exception):
    """The stage is not applicable to the current event phase."""


class CycleConfigurationError(ValueError):
    pass


@dataclass(frozen=True, kw_only=True)
class CycleOperations:
    fantasy_snapshot: Callable[[int], None]
    official_results: Callable[[int], None]
    score_breakdown: Callable[[int], None]
    forecast_review: Callable[[int], None]
    backtest_cache: Callable[[int], None]
    next_forecasts: Callable[[int], None]

    def for_name(self, name: str) -> Callable[[int], None]:
        return getattr(self, name)


def error_outcome(error: Exception) -> str:
    if isinstance(error, IncompleteOfficialResultsError):
        return "waiting"
    return "retrying" if error_kind(error) == "network" else "failed"


def error_kind(error: Exception) -> str:
    if isinstance(error, (ConnectionError, TimeoutError, httpx.TransportError)):
        return "network"
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        return "network" if code >= 500 or code == 429 else "configuration"
    if isinstance(error, CycleConfigurationError):
        return "configuration"
    if isinstance(error, ValueError):
        return "validation"
    return "internal"


def safe_error(error: Exception) -> str:
    kind = "incomplete" if error_outcome(error) == "waiting" else error_kind(error)
    return {
        "network": "官方数据源暂时无法连接，请稍后重试。",
        "incomplete": "官方数据尚未完整发布，保留最后有效数据。",
        "validation": "数据未通过格式或完整性校验，未覆盖有效结果。",
        "configuration": "赛季或数据源配置不可用，请检查本地配置。",
        "internal": "运行发生内部错误，请检查本地日志。",
    }[kind]


def merge_outcome(
    current: str, incoming: str, message: str | None, error: str | None
) -> tuple[str, str | None]:
    if incoming == "failed":
        return "failed", error
    if current == "failed":
        return "failed", message
    if "waiting" in (current, incoming):
        return "waiting", error or message
    return "succeeded", None

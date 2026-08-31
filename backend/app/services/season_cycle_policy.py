from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256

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


def fingerprint(season: int) -> str:
    return sha256(f"season-cycle:{season}".encode()).hexdigest()


def error_outcome(error: Exception) -> str:
    if isinstance(error, IncompleteOfficialResultsError):
        return "waiting"
    return "retrying" if error_kind(error) == "network" else "failed"


def error_kind(error: Exception) -> str:
    if isinstance(error, (ConnectionError, TimeoutError)):
        return "network"
    if isinstance(error, ValueError):
        return "validation"
    return "internal"


def merge_outcome(
    current: str, incoming: str, message: str | None, error: str | None
) -> tuple[str, str | None]:
    if "failed" in (current, incoming):
        return "failed", error or message
    if "waiting" in (current, incoming):
        return "waiting", error or message
    return "succeeded", None

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from app.persistence.forecast_review_repositories import ForecastReviewRepository
from app.seed.import_2026 import BackfillEvent, CalendarEvent, load_event_calendar, load_manifest
from app.services.ingestion import IngestionResult, IngestionService, IngestionStatus
from app.services.official_results import OfficialResultsIngestionService
from app.services.score_breakdowns import ScoreBreakdownService
from app.sources.base import SourceAdapter, SourceContext
from app.sources.official_results import OfficialResultsAdapter


@dataclass(frozen=True, kw_only=True)
class OfficialRefreshAdapters:
    fantasy: SourceAdapter
    results: OfficialResultsAdapter


@dataclass(frozen=True, kw_only=True)
class OfficialRoundRefreshResult:
    round_number: int
    event_name: str
    fantasy_status: IngestionStatus
    fantasy_snapshot_id: int | None
    result_session_count: int
    score_row_count: int
    errors: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class _RefreshDetails:
    session_count: int = 0
    score_count: int = 0
    errors: tuple[str, ...] = ()


class OfficialRoundRefreshService:
    def __init__(
        self,
        session: Session,
        clock: Callable[[], datetime],
        adapters: OfficialRefreshAdapters,
    ) -> None:
        self._session = session
        self._clock = clock
        self._adapters = adapters

    def refresh(self, round_number: int) -> OfficialRoundRefreshResult:
        event, fantasy_event = _events(round_number)
        context = SourceContext(
            season=2026,
            round_number=event.round_number,
            event_name=event.event_name,
            snapshot_phase=fantasy_event.snapshot_phase,
        )
        fantasy = IngestionService(self._session).refresh(self._adapters.fantasy, context)
        if fantasy.errors or event.race_date >= self._clock().date():
            return _result(event, fantasy, _RefreshDetails(errors=fantasy.errors))
        try:
            sessions = OfficialResultsIngestionService(
                self._session, self._adapters.results
            ).refresh(event)
            score_count = ScoreBreakdownService(self._session).rebuild(2026, round_number)
            ForecastReviewRepository(self._session).review_completed(self._clock())
        except Exception as error:
            return _result(event, fantasy, _RefreshDetails(errors=(str(error),)))
        return _result(
            event,
            fantasy,
            _RefreshDetails(session_count=len(sessions), score_count=score_count),
        )


def _events(round_number: int) -> tuple[CalendarEvent, BackfillEvent]:
    event = next(
        (item for item in load_event_calendar().events if item.round_number == round_number),
        None,
    )
    fantasy = next(
        (item for item in load_manifest().events if item.round_number == round_number),
        None,
    )
    if event is None or fantasy is None:
        raise ValueError(f"round {round_number} is not available in the 2026 official manifest")
    return event, fantasy


def _result(
    event: CalendarEvent,
    fantasy: IngestionResult,
    details: _RefreshDetails,
) -> OfficialRoundRefreshResult:
    return OfficialRoundRefreshResult(
        round_number=event.round_number,
        event_name=event.event_name,
        fantasy_status=fantasy.status,
        fantasy_snapshot_id=fantasy.snapshot_id,
        result_session_count=details.session_count,
        score_row_count=details.score_count,
        errors=details.errors,
    )

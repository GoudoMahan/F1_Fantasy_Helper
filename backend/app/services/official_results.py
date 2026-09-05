from dataclasses import replace

import httpx
from sqlalchemy.orm import Session

from app.persistence.result_repositories import (
    OfficialResultRepository,
    ResultImportSummary,
)
from app.seed.import_2026 import CalendarEvent
from app.sources.official_results import (
    OfficialResultsAdapter,
    ResultContext,
    ResultRawSnapshot,
    ResultSession,
)


class IncompleteOfficialResultsError(ValueError):
    """Raised when an official classification is not complete."""


class OfficialResultsIngestionService:
    def __init__(
        self,
        session: Session,
        adapter: OfficialResultsAdapter,
        expected_driver_count: int = 22,
    ) -> None:
        self._repository = OfficialResultRepository(session)
        self._adapter = adapter
        self._expected_driver_count = expected_driver_count

    def refresh(self, event: CalendarEvent) -> tuple[ResultImportSummary, ...]:
        race_context = _context(event, ResultSession.RACE)
        race_raw = self._fetch(race_context)
        sessions = self._adapter.available_sessions(race_raw)
        required = {ResultSession.QUALIFYING, ResultSession.STARTING_GRID, ResultSession.RACE}
        if not required.issubset(sessions):
            raise IncompleteOfficialResultsError("official sessions not fully published")
        batches = []
        for session in sessions:
            context = replace(race_context, session=session)
            raw = race_raw if session is ResultSession.RACE else self._fetch(context)
            batches.append(self._validated(raw))
        return tuple(self._repository.save(batch) for batch in batches)

    def _validated(self, raw: ResultRawSnapshot):
        try:
            batch = self._adapter.parse(raw)
        except ValueError as error:
            if str(error) == "official result table is empty":
                raise IncompleteOfficialResultsError(str(error)) from error
            raise
        report = self._adapter.validate(batch, self._expected_driver_count)
        if not report.is_complete:
            session = raw.context.session.value
            raise IncompleteOfficialResultsError(f"{session}: {'; '.join(report.errors)}")
        return batch

    def _fetch(self, context: ResultContext) -> ResultRawSnapshot:
        try:
            return self._adapter.fetch(context)
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                raise IncompleteOfficialResultsError("official result not published") from error
            raise


def _context(event: CalendarEvent, session: ResultSession) -> ResultContext:
    source_url = str(event.source_url).rstrip("/")
    return ResultContext(
        season=2026,
        round_number=event.round_number,
        meeting_key=event.meeting_key,
        event_name=event.event_name,
        event_slug=source_url.rsplit("/", 1)[-1],
        session=session,
    )

from dataclasses import replace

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
        race_raw = self._adapter.fetch(race_context)
        sessions = self._adapter.available_sessions(race_raw)
        summaries: list[ResultImportSummary] = []
        for session in sessions:
            context = replace(race_context, session=session)
            raw = race_raw if session is ResultSession.RACE else self._adapter.fetch(context)
            summaries.append(self._save(raw))
        return tuple(summaries)

    def _save(self, raw: ResultRawSnapshot) -> ResultImportSummary:
        batch = self._adapter.parse(raw)
        report = self._adapter.validate(batch, self._expected_driver_count)
        if not report.is_complete:
            session = raw.context.session.value
            raise IncompleteOfficialResultsError(f"{session}: {'; '.join(report.errors)}")
        return self._repository.save(batch)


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

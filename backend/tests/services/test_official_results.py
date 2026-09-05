from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.models import SessionResult
from app.persistence.repositories import SnapshotRepository
from app.persistence.result_models import ResultSourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.seed.load_seed import parse_seed
from app.services.official_results import (
    IncompleteOfficialResultsError,
    OfficialResultsIngestionService,
)
from app.sources.official_results import (
    OfficialResultsAdapter,
    ResultContext,
    ResultRawSnapshot,
    ResultSession,
)

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_refresh_imports_available_official_sessions(session: Session) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    event = load_event_calendar().events[10]
    service = OfficialResultsIngestionService(session, _FixtureResultsAdapter(), 1)

    # Act
    summaries = service.refresh(event)

    # Assert
    assert len(summaries) == 3
    assert session.scalar(select(func.count(ResultSourceSnapshot.id))) == 3
    results = session.scalars(select(SessionResult).order_by(SessionResult.session_type)).all()
    assert [result.session_type for result in results] == ["qualifying", "race"]
    assert results[1].grid_position == 3
    assert results[1].finish_position == 1


class _FixtureResultsAdapter(OfficialResultsAdapter):
    def fetch(self, context: ResultContext) -> ResultRawSnapshot:
        return ResultRawSnapshot.from_text(
            _result_html(context.session),
            context,
            datetime(2026, 8, 30, tzinfo=UTC),
        )


def test_missing_race_navigation_does_not_mark_results_complete(session: Session) -> None:
    class EmptyAdapter(_FixtureResultsAdapter):
        def available_sessions(self, raw):
            return ()

    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    service = OfficialResultsIngestionService(session, EmptyAdapter(), 1)
    with pytest.raises(IncompleteOfficialResultsError):
        service.refresh(load_event_calendar().events[10])
    assert session.scalar(select(func.count(ResultSourceSnapshot.id))) == 0


@pytest.mark.parametrize("unpublished", ["404", "empty-table"])
def test_unpublished_results_preserve_saved_classifications(session, unpublished):
    class WaitingAdapter(_FixtureResultsAdapter):
        def fetch(self, context):
            if unpublished == "404":
                response = httpx.Response(404, request=httpx.Request("GET", context.source_url))
                response.raise_for_status()
            raw = super().fetch(context)
            html = raw.text[: raw.text.index("<table>")] + "<table><tr><th>Pos.</th></tr></table>"
            return ResultRawSnapshot.from_text(html, context, raw.fetched_at)

    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    event = load_event_calendar().events[10]
    OfficialResultsIngestionService(session, _FixtureResultsAdapter(), 1).refresh(event)
    before = session.scalar(select(func.count(ResultSourceSnapshot.id)))

    with pytest.raises(IncompleteOfficialResultsError):
        OfficialResultsIngestionService(session, WaitingAdapter(), 1).refresh(event)

    assert session.scalar(select(func.count(ResultSourceSnapshot.id))) == before


def _result_html(session: ResultSession) -> str:
    position = "1" if session is ResultSession.RACE else "3"
    links = ""
    if session is ResultSession.RACE:
        links = """
        <a href="/en/results/2026/races/1291/hungary/qualifying">Qualifying</a>
        <a href="/en/results/2026/races/1291/hungary/starting-grid">Grid</a>
        <a href="/en/results/2026/races/1291/hungary/race-result">Race</a>
        """
    return f"""
    {links}
    <table>
      <tr><th>Pos.</th><th>No.</th><th>Driver</th><th>Team</th>
          <th>Time / Retired</th></tr>
      <tr><td>{position}</td><td>12</td><td>Kimi Antonelli ANT</td>
          <td>Mercedes</td><td>Finished</td></tr>
    </table>
    """

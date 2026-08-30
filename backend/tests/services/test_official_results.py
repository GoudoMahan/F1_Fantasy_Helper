from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.models import SessionResult
from app.persistence.repositories import SnapshotRepository
from app.persistence.result_models import ResultSourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.seed.load_seed import parse_seed
from app.services.official_results import OfficialResultsIngestionService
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

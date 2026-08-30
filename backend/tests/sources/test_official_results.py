from datetime import UTC, datetime

from app.domain.enums import SessionStatus
from app.sources.official_results import (
    OfficialResultsAdapter,
    ResultContext,
    ResultRawSnapshot,
    ResultSession,
)

RESULTS_HTML = """
<table>
  <tr><th>Pos.</th><th>No.</th><th>Driver</th><th>Team</th><th>Laps</th>
      <th>Time / Retired</th><th>Pts.</th></tr>
  <tr><td>1</td><td>1</td><td>Lando Norris NOR</td><td>McLaren</td>
      <td>72</td><td>2:04:44.859</td><td>25</td></tr>
  <tr><td>17</td><td>23</td><td>Alexander Albon ALB</td><td>Williams</td>
      <td>66</td><td>DNF</td><td>0</td></tr>
  <tr><td>DQ</td><td>55</td><td>Carlos Sainz SAI</td><td>Williams</td>
      <td>70</td><td>DSQ</td><td>0</td></tr>
</table>
"""


def test_parses_official_race_classification_and_statuses() -> None:
    # Arrange
    adapter = OfficialResultsAdapter()
    raw = ResultRawSnapshot.from_text(
        RESULTS_HTML,
        _context(ResultSession.RACE),
        datetime(2026, 8, 30, tzinfo=UTC),
    )

    # Act
    batch = adapter.parse(raw)

    # Assert
    assert len(batch.entries) == 3
    assert batch.entries[0].driver_name == "Lando Norris"
    assert batch.entries[0].finish_position == 1
    assert batch.entries[0].status is SessionStatus.CLASSIFIED
    assert batch.entries[1].finish_position == 17
    assert batch.entries[1].status is SessionStatus.NOT_CLASSIFIED
    assert batch.entries[2].finish_position is None
    assert batch.entries[2].status is SessionStatus.DISQUALIFIED


def test_parses_official_qualifying_table() -> None:
    # Arrange
    html = """
    <table>
      <tr><th>Pos.</th><th>No.</th><th>Driver</th><th>Team</th>
          <th>Q1</th><th>Q2</th><th>Q3</th><th>Laps</th></tr>
      <tr><td>1</td><td>1</td><td>Lando Norris NOR</td><td>McLaren</td>
          <td>1:12.695</td><td>1:11.628</td><td>1:11.163</td><td>21</td></tr>
    </table>
    """
    raw = ResultRawSnapshot.from_text(
        html,
        _context(ResultSession.QUALIFYING),
        datetime(2026, 8, 30, tzinfo=UTC),
    )

    # Act
    batch = OfficialResultsAdapter().parse(raw)

    # Assert
    assert batch.entries[0].driver_number == 1
    assert batch.entries[0].finish_position == 1
    assert batch.entries[0].team_name == "McLaren"


def test_discovers_only_supported_sessions_linked_by_official_page() -> None:
    # Arrange
    html = """
    <a href="/en/results/2026/races/1292/netherlands/fastest-laps">Fastest laps</a>
    <a href="/en/results/2026/races/1292/netherlands/qualifying">Qualifying</a>
    <a href="/en/results/2026/races/1292/netherlands/sprint-grid">Sprint grid</a>
    <a href="/en/results/2026/races/1292/netherlands/sprint-results">Sprint</a>
    <a href="/en/results/2026/races/1292/netherlands/starting-grid">Grid</a>
    <a href="/en/results/2026/races/1292/netherlands/race-result">Race</a>
    """
    raw = ResultRawSnapshot.from_text(
        html,
        _context(ResultSession.RACE),
        datetime(2026, 8, 30, tzinfo=UTC),
    )

    # Act
    sessions = OfficialResultsAdapter().available_sessions(raw)

    # Assert
    assert sessions == (
        ResultSession.QUALIFYING,
        ResultSession.SPRINT_GRID,
        ResultSession.SPRINT,
        ResultSession.STARTING_GRID,
        ResultSession.RACE,
    )


def test_qualifying_may_omit_non_participants_but_race_must_be_complete() -> None:
    # Arrange
    qualifying = ResultRawSnapshot.from_text(
        RESULTS_HTML,
        _context(ResultSession.QUALIFYING),
        datetime(2026, 8, 30, tzinfo=UTC),
    )
    race = ResultRawSnapshot.from_text(
        RESULTS_HTML,
        _context(ResultSession.RACE),
        datetime(2026, 8, 30, tzinfo=UTC),
    )
    adapter = OfficialResultsAdapter()

    # Act
    qualifying_report = adapter.validate(adapter.parse(qualifying), expected_driver_count=4)
    race_report = adapter.validate(adapter.parse(race), expected_driver_count=4)

    # Assert
    assert qualifying_report.is_complete
    assert not race_report.is_complete
    assert race_report.errors == ("expected 4 drivers; got 3",)


def _context(session: ResultSession) -> ResultContext:
    return ResultContext(
        season=2026,
        round_number=12,
        meeting_key=1292,
        event_name="Dutch Grand Prix",
        event_slug="netherlands",
        session=session,
    )

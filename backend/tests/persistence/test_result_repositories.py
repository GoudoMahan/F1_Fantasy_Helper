from dataclasses import replace
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.models import AssetRecord, SessionResult
from app.persistence.repositories import SnapshotRepository
from app.persistence.result_models import ResultSourceSnapshot
from app.persistence.result_repositories import OfficialResultRepository
from app.seed.load_seed import parse_seed
from app.sources.official_results import (
    OfficialResultBatch,
    OfficialResultsAdapter,
    ResultContext,
    ResultRawSnapshot,
    ResultSession,
)

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_official_result_import_is_idempotent_and_preserves_raw_source(
    session: Session,
) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    batch = _result_batch(ResultSession.RACE, "1", "Finished")
    repository = OfficialResultRepository(session)

    # Act
    first = repository.save(batch)
    second = repository.save(batch)

    # Assert
    assert first.source_snapshot_id == second.source_snapshot_id
    assert second.reused is True
    assert session.scalar(select(func.count(ResultSourceSnapshot.id))) == 1
    assert session.scalar(select(func.count(SessionResult.id))) == 1


def test_starting_grid_and_race_result_merge_into_one_driver_session(
    session: Session,
) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    repository = OfficialResultRepository(session)

    # Act
    repository.save(_result_batch(ResultSession.STARTING_GRID, "4", ""))
    repository.save(_result_batch(ResultSession.RACE, "2", "+5.000s"))

    # Assert
    result = session.scalar(select(SessionResult))
    assert result is not None
    assert result.session_type == "race"
    assert result.grid_position == 4
    assert result.finish_position == 2


def test_official_camara_resolves_fantasy_accent(
    session: Session,
) -> None:
    # Arrange
    seed = parse_seed(SEED_PATH)
    assets = tuple(
        replace(asset, name="Rafael Câmara") if asset.name == "Kimi Antonelli" else asset
        for asset in seed.assets
    )
    SnapshotRepository(session).save_validated(replace(seed, assets=assets))
    batch = _result_batch(ResultSession.RACE, "2", "+5.000s")
    entry = replace(batch.entries[0], driver_name="Rafael Camara")

    # Act
    OfficialResultRepository(session).save(replace(batch, entries=(entry,)))

    # Assert
    assert session.scalar(select(AssetRecord.name).join(SessionResult)) == "Rafael Câmara"


def _result_batch(
    session: ResultSession,
    position: str,
    result_text: str,
) -> OfficialResultBatch:
    html = f"""
    <table>
      <tr><th>Pos.</th><th>No.</th><th>Driver</th><th>Team</th>
          <th>Time / Retired</th></tr>
      <tr><td>{position}</td><td>12</td><td>Kimi Antonelli ANT</td>
          <td>Mercedes</td><td>{result_text}</td></tr>
    </table>
    """
    context = ResultContext(
        season=2026,
        round_number=11,
        meeting_key=1291,
        event_name="Hungarian Grand Prix",
        event_slug="hungary",
        session=session,
    )
    raw = ResultRawSnapshot.from_text(html, context, parse_seed(SEED_PATH).fetched_at)
    return OfficialResultsAdapter().parse(raw)

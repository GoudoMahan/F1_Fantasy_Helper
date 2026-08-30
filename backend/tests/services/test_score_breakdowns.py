from dataclasses import replace
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.assets import SnapshotPhase
from app.domain.enums import QualifyingStage, SessionStatus
from app.domain.scoring import DriverWeekendInput
from app.persistence.models import (
    AssetRecord,
    Event,
    ScoreBreakdownRecord,
    SessionResult,
)
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.score_breakdowns import ScoreBreakdownService, _qualifying_stage

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_constructor_stage_handles_one_q3_driver_and_one_q1_driver() -> None:
    # Arrange
    weekends = (
        DriverWeekendInput(qualifying_position=7),
        DriverWeekendInput(qualifying_position=18),
    )

    # Act
    stage = _qualifying_stage(weekends)

    # Assert
    assert stage is QualifyingStage.ONE_Q3


def test_rebuild_reconciles_known_driver_categories_to_official_round_total(
    session: Session,
) -> None:
    # Arrange
    seed = parse_seed(SEED_PATH)
    assets = tuple(
        replace(asset, round_points=28 if asset.name == "Kimi Antonelli" else 0)
        for asset in seed.assets
    )
    final = replace(
        seed,
        assets=assets,
        snapshot_phase=SnapshotPhase.FINAL,
        raw_content=seed.raw_content + "\nfinal",
    )
    SnapshotRepository(session).save_validated(final)
    event = session.scalar(select(Event).where(Event.round_number == 11))
    kimi = session.scalar(select(AssetRecord).where(AssetRecord.name == "Kimi Antonelli"))
    assert event is not None and kimi is not None
    session.add_all(
        [
            SessionResult(
                event_id=event.id,
                asset_id=kimi.id,
                session_type="qualifying",
                finish_position=3,
                status=SessionStatus.CLASSIFIED,
            ),
            SessionResult(
                event_id=event.id,
                asset_id=kimi.id,
                session_type="race",
                grid_position=3,
                finish_position=1,
                status=SessionStatus.CLASSIFIED,
            ),
        ]
    )
    session.commit()

    # Act
    ScoreBreakdownService(session).rebuild(2026, 11)

    # Assert
    rows = session.scalars(
        select(ScoreBreakdownRecord).where(ScoreBreakdownRecord.asset_id == kimi.id)
    ).all()
    categories = {row.category: row.points for row in rows}
    assert categories["qualifying_result"] == 8
    assert categories["race_positions_gained"] == 2
    assert categories["race_result"] == 25
    assert categories["fantasy_round_total"] == 28
    assert categories["unresolved_official_components"] == -7
    lewis = session.scalar(select(AssetRecord).where(AssetRecord.name == "Lewis Hamilton"))
    assert lewis is not None
    lewis_rows = session.scalars(
        select(ScoreBreakdownRecord).where(ScoreBreakdownRecord.asset_id == lewis.id)
    ).all()
    lewis_categories = {row.category: row.points for row in lewis_rows}
    assert lewis_categories["qualifying_result"] == -5

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.domain.assets import SnapshotPhase
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.backtest_cases import BacktestCaseBuilder
from app.services.backtest_input_signatures import BacktestInputSignatureQuery

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_backtest_cases_use_official_team_lock_deadline(session: Session) -> None:
    # Arrange
    seed = parse_seed(SEED_PATH)
    history = replace(
        seed,
        round_number=12,
        event_name="Dutch Grand Prix",
        fetched_at=datetime(2026, 9, 4, 12, tzinfo=UTC),
        raw_content="round-12-before-real-lock",
        snapshot_phase=SnapshotPhase.FINAL,
        assets=tuple(replace(asset, round_points=12) for asset in seed.assets),
    )
    actual = replace(
        seed,
        round_number=13,
        event_name="Italian Grand Prix",
        fetched_at=datetime(2026, 9, 7, 12, tzinfo=UTC),
        raw_content="round-13-final",
        snapshot_phase=SnapshotPhase.FINAL,
        assets=tuple(replace(asset, round_points=13) for asset in seed.assets),
    )
    latest_actual = replace(
        actual,
        fetched_at=datetime(2026, 9, 7, 13, tzinfo=UTC),
        raw_content="round-13-latest-final",
        assets=tuple(
            replace(
                asset,
                round_change_tenths=(
                    -6 if asset.name == "Kimi Antonelli" else asset.round_change_tenths
                ),
            )
            for asset in actual.assets
        ),
    )
    repository = SnapshotRepository(session)
    repository.save_validated(history)
    repository.save_validated(actual)
    repository.save_validated(latest_actual)

    # Act
    cases = tuple(case for case in BacktestCaseBuilder(session).build() if case.target_round == 13)

    # Assert: the Friday snapshot is after weekend start but before Saturday's actual lock.
    assert len(cases) == 33
    assert BacktestInputSignatureQuery(session).get().through_round == 13
    assert cases[0].target_lock_time == datetime(2026, 9, 5, 14, tzinfo=UTC)
    assert cases[0].input_snapshots[-1].fetched_at == datetime(2026, 9, 4, 12, tzinfo=UTC)
    assert {case.asset.name: case.actual_price_change_tenths for case in cases}[
        "Kimi Antonelli"
    ] == -6


def test_late_backfill_and_pre_event_zero_cannot_replace_previous_result(session: Session):
    # Arrange: R11 is available, but R12 was only finalized after R13 locked.
    seed = parse_seed(SEED_PATH)
    repository = SnapshotRepository(session)
    for number, phase, day in (
        (11, SnapshotPhase.FINAL, 1),
        (12, SnapshotPhase.PRE_EVENT, 2),
        (12, SnapshotPhase.FINAL, 6),
        (13, SnapshotPhase.FINAL, 7),
    ):
        repository.save_validated(replace(
            seed, round_number=number, event_name=f"Round {number}",
            raw_content=f"{number}-{phase}", snapshot_phase=phase,
            fetched_at=datetime(2026, 9, day, tzinfo=UTC),
            assets=tuple(replace(asset, round_points=0) for asset in seed.assets),
        ))

    # Act
    cases = BacktestCaseBuilder(session).build()

    # Assert
    assert not any(case.target_round == 13 for case in cases)
    assert BacktestInputSignatureQuery(session).get() is None

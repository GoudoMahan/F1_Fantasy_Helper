import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import SnapshotPhase
from app.persistence.forecast_models import ForecastRunRecord
from app.persistence.models import (
    Event,
    ScoreBreakdownRecord,
    Season,
    SessionResult,
    SourceSnapshot,
)
from app.persistence.repositories import SnapshotRepository
from app.seed.import_2026 import load_event_calendar
from app.seed.load_seed import parse_seed
from app.services.official_results import IncompleteOfficialResultsError
from app.services.score_breakdowns import ScoreBreakdownService
from app.services.season_cycle import SeasonCycleService
from app.services.season_cycle_operations import due_rounds, production_operations
from app.services.season_cycle_policy import CycleOperations
from app.sources.base import RawSnapshot, RawSnapshotMetadata
from app.sources.fantasy_public import FantasyPublicAdapter

SEED = Path(__file__).parents[2] / "app/seed/2026_round_11.json"


def _seed(session: Session):
    batch = parse_seed(SEED)
    for number in (11, 12, 13):
        SnapshotRepository(session).save_validated(
            replace(batch, round_number=number, raw_content=f"fixture-{number}")
        )
    return batch


def test_due_rounds_includes_next_event_beyond_backfill_manifest() -> None:
    assert 14 in due_rounds(lambda: datetime(2026, 9, 7, tzinfo=UTC))


def test_waiting_history_cannot_starve_unlocked_snapshot(session: Session) -> None:
    session.add(Season(year=2026))
    session.commit()
    calls = []
    ready = False

    def clock():
        return datetime(2026, 9, 7, tzinfo=UTC)

    stages = production_operations(session, clock, FixtureFantasy())

    def snapshot(number):
        calls.append(number)
        if number == 14:
            stages.fantasy_snapshot(number)
        elif not ready:
            raise IncompleteOfficialResultsError("not published")

    operations = {name: lambda _: None for name in CycleOperations.__annotations__}
    operations["fantasy_snapshot"] = snapshot
    service = SeasonCycleService(
        session=session, clock=clock, planner=lambda: (13, 14),
        operations=CycleOperations(**operations), sleeper=lambda _: None, notifier=lambda _: None,
    )
    run = service.start(2026, "scheduled")
    assert run.status == "waiting"
    assert calls == [14, 13]
    source = session.scalar(select(SourceSnapshot).join(Event).where(Event.round_number == 14))
    assert source is not None and source.snapshot_phase == SnapshotPhase.PRE_EVENT
    assert all(
        step.status == "waiting"
        for step in run.steps
        if step.round_number == 14 and step.step_name != "fantasy_snapshot"
    )
    ready = True
    assert service.retry(run.id).status == "succeeded"
    assert calls == [14, 13, 13]


@pytest.mark.parametrize("seconds", [-1, 0])
def test_unpublished_preview_never_blocks_history_or_runs_twice(session: Session, seconds: int):
    session.add(Season(year=2026))
    session.commit()
    calls = []
    lock = load_event_calendar().events[13].lock_at

    def snapshot(number):
        calls.append(number)
        if number == 14:
            raise IncompleteOfficialResultsError("not published")

    operations = {name: lambda _: None for name in CycleOperations.__annotations__}
    operations["fantasy_snapshot"] = snapshot
    service = SeasonCycleService(
        session=session, clock=lambda: lock + timedelta(seconds=seconds), planner=lambda: (13, 14),
        operations=CycleOperations(**operations), sleeper=lambda _: None, notifier=lambda _: None,
    )
    run = service.start(2026, "scheduled")
    assert run.status == "waiting"
    assert calls == ([14, 13] if seconds < 0 else [13, 14])
    assert all(step.status == "succeeded" for step in run.steps if step.round_number == 13)


def test_preview_failure_is_not_hidden_by_history_wait(session: Session) -> None:
    session.add(Season(year=2026))
    session.commit()
    notices = []

    def snapshot(number):
        if number == 14:
            raise ValueError("invalid feed")
        raise IncompleteOfficialResultsError("not published")

    def clock():
        return datetime(2026, 9, 7, tzinfo=UTC)

    service = SeasonCycleService(
        session=session, clock=clock, planner=lambda: (13, 14),
        operations=replace(production_operations(session, clock), fantasy_snapshot=snapshot),
        sleeper=lambda _: None, notifier=notices.append,
    )
    run = service.start(2026, "scheduled")
    failed = next(step for step in run.steps if step.status == "failed")
    assert run.status == "failed" and failed.round_number == 14
    assert notices == [failed.error] == [run.error]


def test_scheduler_recovers_old_round_with_failed_downstream_step(session: Session) -> None:
    batch = parse_seed(SEED)
    SnapshotRepository(session).save_validated(
        replace(
            batch,
            snapshot_phase=SnapshotPhase.FINAL,
            assets=tuple(replace(a, round_points=20) for a in batch.assets),
        )
    )
    event = session.scalar(select(Event).where(Event.round_number == 11))
    ScoreBreakdownService(session).rebuild(2026, 11)
    session.add(
        SessionResult(
            event_id=event.id,
            asset_id=1,
            session_type="race",
            finish_position=1,
            status="classified",
        )
    )
    session.commit()

    def clock():
        return datetime(2026, 9, 7, tzinfo=UTC)

    calls = {name: lambda _: None for name in CycleOperations.__annotations__}

    def unavailable(_):
        raise RuntimeError("cache build interrupted")

    calls["backtest_cache"] = unavailable
    run = SeasonCycleService(
        session=session,
        clock=clock,
        planner=lambda: (11,),
        operations=CycleOperations(**calls),
        sleeper=lambda _: None,
        notifier=lambda _: None,
    ).start(2026, "scheduled")

    assert run.status == "failed"
    assert 11 in due_rounds(clock, session)


def test_production_generates_three_idempotent_strategy_versions(session: Session) -> None:
    _seed(session)
    operations = production_operations(session, lambda: datetime(2026, 9, 5, tzinfo=UTC))
    operations.next_forecasts(13)
    operations.next_forecasts(13)
    rows = session.scalars(select(ForecastRunRecord)).all()
    assert sorted(row.strategy for row in rows) == ["aggressive", "balanced", "stable"]


def test_final_publication_on_race_day_forecasts_following_event(session: Session) -> None:
    batch = _seed(session)
    SnapshotRepository(session).save_validated(
        replace(
            batch, round_number=13, snapshot_phase=SnapshotPhase.FINAL, raw_content="race-day-final"
        )
    )

    production_operations(session, lambda: datetime(2026, 9, 6, 23, tzinfo=UTC)).next_forecasts(13)

    rounds = session.scalars(
        select(Event.round_number).join(ForecastRunRecord, ForecastRunRecord.event_id == Event.id)
    ).all()
    assert rounds == [14, 14, 14]


def test_pre_event_refresh_uses_full_calendar_not_manifest(session: Session) -> None:
    adapter = FixtureFantasy()
    operations = production_operations(session, lambda: datetime(2026, 9, 7, tzinfo=UTC), adapter)
    operations.fantasy_snapshot(14)
    source = session.scalar(select(SourceSnapshot).join(Event).where(Event.round_number == 14))
    assert source is not None
    assert source.snapshot_phase == SnapshotPhase.PRE_EVENT


def test_unpublished_race_points_cannot_replace_final_snapshot(session: Session) -> None:
    _seed(session)
    before = session.scalar(select(func.count(SourceSnapshot.id)))
    operations = production_operations(
        session, lambda: datetime(2026, 9, 7, tzinfo=UTC), FixtureFantasy()
    )
    with pytest.raises(IncompleteOfficialResultsError):
        operations.fantasy_snapshot(13)
    assert session.scalar(select(func.count(SourceSnapshot.id))) == before


def test_resumed_scoring_replaces_old_totals_from_persisted_inputs(session: Session) -> None:
    # Arrange: a prior process saved corrected input after the old scoring succeeded.
    batch = parse_seed(SEED)
    final = replace(
        batch,
        snapshot_phase=SnapshotPhase.FINAL,
        assets=tuple(replace(a, round_points=10) for a in batch.assets),
    )
    SnapshotRepository(session).save_validated(final)
    ScoreBreakdownService(session).rebuild(2026, 11)
    corrected = replace(
        final,
        raw_content="corrected",
        fetched_at=datetime(2026, 9, 5, tzinfo=UTC),
        assets=tuple(replace(a, round_points=20) for a in batch.assets),
    )
    SnapshotRepository(session).save_validated(corrected)

    # Act: a new process has no in-memory knowledge of the earlier update.
    production_operations(session, lambda: datetime(2026, 9, 5, tzinfo=UTC)).score_breakdown(11)

    # Assert
    totals = session.scalars(
        select(ScoreBreakdownRecord.points).where(
            ScoreBreakdownRecord.category == "fantasy_round_total"
        )
    ).all()
    assert totals and set(totals) == {20}


class FixtureFantasy(FantasyPublicAdapter):
    def fetch(self, context):
        batch = parse_seed(SEED)
        values = [
            dict(
                Skill=1 if a.kind == "driver" else 2,
                Value=a.price_tenths / 10,
                OldPlayerValue=a.price_tenths / 10,
                FUllName=a.name,
                TeamName=a.team_name,
                OverallPpints=str(a.season_points),
                GamedayPoints="0",
                SelectedPercentage="1",
                IsActive="1",
                RacePoints="",
            )
            for a in batch.assets
        ]
        return RawSnapshot.from_text(
            json.dumps({"Data": {"Value": values}}),
            RawSnapshotMetadata(
                source_url="fixture://fantasy",
                fetched_at=datetime(2026, 9, 7, tzinfo=UTC),
                context=context,
            ),
        )

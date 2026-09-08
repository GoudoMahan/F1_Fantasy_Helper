from dataclasses import replace
from datetime import timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.domain.assets import NormalizedAssetSnapshot, NormalizedBatch, SnapshotPhase
from app.persistence.repositories import SnapshotRepository
from app.seed.import_2026 import CalendarEvent, load_event_calendar
from app.seed.load_seed import parse_seed

SEED_PATH = Path(__file__).parent / "seed" / "2026_round_11.json"
LAST_FINAL_ROUND = 12
LAST_SEEDED_ROUND = 13


def seed_e2e_database(session: Session) -> None:
    seed = parse_seed(SEED_PATH)
    calendar = load_event_calendar()
    repository = SnapshotRepository(session)
    for event in calendar.events[:LAST_SEEDED_ROUND]:
        repository.save_validated(_round_batch(seed, event))


def _round_batch(seed: NormalizedBatch, event: CalendarEvent) -> NormalizedBatch:
    is_final = event.round_number <= LAST_FINAL_ROUND
    fetched_at = (
        event.lock_at + timedelta(days=1)
        if is_final
        else event.lock_at - timedelta(hours=1)
    )
    return replace(
        seed,
        round_number=event.round_number,
        event_name=event.event_name,
        source_url=str(event.source_url),
        fetched_at=fetched_at,
        timestamp_precision="second",
        raw_content=f"e2e-fixture-round-{event.round_number}",
        snapshot_phase=SnapshotPhase.FINAL if is_final else SnapshotPhase.PRE_EVENT,
        assets=tuple(_asset_at_round(asset, event.round_number) for asset in seed.assets),
    )


def _asset_at_round(asset: NormalizedAssetSnapshot, round_number: int) -> NormalizedAssetSnapshot:
    scored_round = min(round_number, LAST_FINAL_ROUND)
    season_points = asset.season_points * scored_round // 11
    previous_points = asset.season_points * max(scored_round - 1, 0) // 11
    return replace(
        asset,
        season_points=season_points,
        round_points=season_points - previous_points if round_number <= LAST_FINAL_ROUND else None,
    )

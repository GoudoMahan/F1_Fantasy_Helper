from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind, RejectedSourceSnapshot, SnapshotPhase
from app.persistence.models import AssetSnapshot
from app.persistence.rejected_snapshots import RejectedSnapshotRepository
from app.persistence.repositories import (
    AssetRepository,
    IncompleteBatchError,
    SnapshotRepository,
)
from app.seed.load_seed import parse_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_seed_import_is_idempotent(session: Session) -> None:
    # Arrange
    batch = parse_seed(SEED_PATH)
    repository = SnapshotRepository(session)

    # Act
    first = repository.save_validated(batch)
    second = repository.save_validated(batch)

    # Assert
    assert first.snapshot_id == second.snapshot_id
    assert second.reused is True
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 33


def test_same_content_in_different_snapshot_phases_is_not_reused(session: Session) -> None:
    # Arrange
    batch = parse_seed(SEED_PATH)
    repository = SnapshotRepository(session)

    # Act
    pre_event = repository.save_validated(batch)
    final = repository.save_validated(replace(batch, snapshot_phase=SnapshotPhase.FINAL))

    # Assert
    assert pre_event.snapshot_id != final.snapshot_id
    assert final.reused is False


def test_valid_retry_promotes_matching_rejected_source_snapshot(session: Session) -> None:
    # Arrange
    batch = parse_seed(SEED_PATH)
    rejected = RejectedSourceSnapshot(
        season=batch.season,
        round_number=batch.round_number,
        event_name=batch.event_name,
        source_url=batch.source_url,
        fetched_at=batch.fetched_at,
        timestamp_precision=batch.timestamp_precision,
        confidence=batch.confidence,
        raw_content=batch.raw_content,
        snapshot_phase=batch.snapshot_phase,
    )
    rejected_summary = RejectedSnapshotRepository(session).save(rejected)

    # Act
    valid_summary = SnapshotRepository(session).save_validated(batch)

    # Assert
    assert valid_summary.snapshot_id == rejected_summary.snapshot_id
    assert valid_summary.reused is False
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 33


def test_prices_are_stored_as_integer_tenths(session: Session) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))

    # Act
    price = session.scalar(
        select(AssetSnapshot.price_tenths)
        .join(AssetSnapshot.asset)
        .where(AssetSnapshot.asset.has(name="Kimi Antonelli"))
    )

    # Assert
    assert price == 256
    assert isinstance(price, int)


def test_incomplete_batch_does_not_write_partial_snapshot(session: Session) -> None:
    # Arrange
    complete = parse_seed(SEED_PATH)
    incomplete = replace(
        complete,
        assets=complete.assets[:-1],
        raw_content=complete.raw_content + "\nmissing-one-record",
    )

    # Act and Assert
    with pytest.raises(IncompleteBatchError, match="22 drivers and 11 constructors"):
        SnapshotRepository(session).save_validated(incomplete)
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 0


def test_out_of_range_price_does_not_write_snapshot(session: Session) -> None:
    # Arrange
    complete = parse_seed(SEED_PATH)
    invalid_asset = replace(complete.assets[0], price_tenths=29)
    invalid = replace(
        complete,
        assets=(invalid_asset, *complete.assets[1:]),
        raw_content=complete.raw_content + "\ninvalid-price",
    )

    # Act and Assert
    with pytest.raises(IncompleteBatchError, match="price_tenths"):
        SnapshotRepository(session).save_validated(invalid)
    assert session.scalar(select(func.count(AssetSnapshot.id))) == 0


def test_lists_drivers_and_constructors_separately(session: Session) -> None:
    # Arrange
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    repository = AssetRepository(session)

    # Act
    drivers = repository.list_assets(2026, AssetKind.DRIVER)
    constructors = repository.list_assets(2026, AssetKind.CONSTRUCTOR)

    # Assert
    assert len(drivers) == 22
    assert len(constructors) == 11
    assert drivers[0].name == "Alexander Albon"
    assert constructors[0].name == "Alpine"

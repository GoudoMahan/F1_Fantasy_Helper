from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.persistence.models import AssetSnapshot
from app.persistence.repositories import AssetRepository, IncompleteBatchError, SnapshotRepository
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

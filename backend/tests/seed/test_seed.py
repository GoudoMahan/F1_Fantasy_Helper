from pathlib import Path

from app.domain.assets import AssetKind
from app.seed.load_seed import parse_seed

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_round_11_seed_has_complete_verified_asset_set() -> None:
    # Arrange and Act
    batch = parse_seed(SEED_PATH)

    # Assert
    drivers = [asset for asset in batch.assets if asset.kind is AssetKind.DRIVER]
    constructors = [asset for asset in batch.assets if asset.kind is AssetKind.CONSTRUCTOR]
    assert len(drivers) == 22
    assert len(constructors) == 11
    assert batch.round_number == 11
    assert batch.source_url == "https://fantasy.formula1.com/feeds/drivers/11_en.json"
    assert batch.timestamp_precision == "day"


def test_seed_keeps_negative_points_and_price_changes() -> None:
    # Arrange
    batch = parse_seed(SEED_PATH)

    # Act
    hulkenberg = next(asset for asset in batch.assets if asset.name == "Nico Hulkenberg")
    aston_martin = next(asset for asset in batch.assets if asset.name == "Aston Martin")

    # Assert
    assert hulkenberg.season_points == -41
    assert hulkenberg.price_tenths == 30
    assert aston_martin.round_change_tenths == -6


def test_seed_has_valid_ranges_unique_names_and_two_drivers_per_team() -> None:
    # Arrange
    batch = parse_seed(SEED_PATH)

    # Act
    keys = [(asset.kind, asset.name.casefold()) for asset in batch.assets]
    drivers_per_team = {
        constructor.name: sum(
            asset.kind is AssetKind.DRIVER and asset.team_name == constructor.name
            for asset in batch.assets
        )
        for constructor in batch.assets
        if constructor.kind is AssetKind.CONSTRUCTOR
    }

    # Assert
    assert len(keys) == len(set(keys))
    assert all(30 <= asset.price_tenths <= 340 for asset in batch.assets)
    assert all(0 <= asset.selection_percent <= 100 for asset in batch.assets)
    assert set(drivers_per_team.values()) == {2}

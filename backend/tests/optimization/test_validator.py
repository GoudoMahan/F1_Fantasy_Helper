from app.domain.assets import AssetKind
from app.optimization.models import CandidateAsset, LineupConstraints, ProposedLineup
from app.optimization.validator import validate_lineup


def test_validates_exact_counts_uniqueness_and_budget() -> None:
    # Arrange
    assets = tuple(
        [_asset(index, AssetKind.DRIVER, 100) for index in range(1, 6)]
        + [_asset(index, AssetKind.CONSTRUCTOR, 200) for index in range(6, 8)]
    )
    lineup = ProposedLineup(driver_ids=(1, 2, 3, 4, 5), constructor_ids=(6, 7))

    # Act
    report = validate_lineup(lineup, assets, LineupConstraints())

    # Assert
    assert report.is_legal
    assert report.total_cost_tenths == 900
    assert report.errors == ()


def test_rejects_duplicates_over_budget_and_excluded_assets() -> None:
    # Arrange
    assets = tuple(
        [_asset(index, AssetKind.DRIVER, 150) for index in range(1, 7)]
        + [_asset(index, AssetKind.CONSTRUCTOR, 200) for index in range(7, 9)]
    )
    lineup = ProposedLineup(driver_ids=(1, 1, 2, 3, 4), constructor_ids=(7, 8))
    constraints = LineupConstraints(excluded_ids=frozenset({8}))

    # Act
    report = validate_lineup(lineup, assets, constraints)

    # Assert
    assert not report.is_legal
    assert "asset IDs must be unique" in report.errors
    assert "lineup exceeds budget" in report.errors
    assert "lineup contains excluded assets" in report.errors


def _asset(asset_id: int, kind: AssetKind, price: int) -> CandidateAsset:
    return CandidateAsset(
        asset_id=asset_id,
        name=f"Asset {asset_id}",
        kind=kind,
        price_tenths=price,
        expected=10,
        p10=5,
        p90=15,
        volatility=4,
        negative_probability=0.1,
    )

from app.domain.assets import AssetKind
from app.forecasting.models import ForecastStrategy
from app.optimization.models import CandidateAsset, LineupConstraints
from app.optimization.search import optimize_lineups
from app.optimization.validator import validate_lineup


def test_optimizer_returns_best_legal_lineup_stably() -> None:
    # Arrange
    drivers = tuple(_asset(index, AssetKind.DRIVER, 80, 20 - index) for index in range(1, 6))
    expensive = _asset(6, AssetKind.DRIVER, 200, 50)
    constructors = (
        _asset(7, AssetKind.CONSTRUCTOR, 100, 20),
        _asset(8, AssetKind.CONSTRUCTOR, 100, 18),
        _asset(9, AssetKind.CONSTRUCTOR, 50, 5),
    )
    assets = (*drivers, expensive, *constructors)
    constraints = LineupConstraints(budget_tenths=650)

    # Act
    first = optimize_lineups(assets, constraints, ForecastStrategy.BALANCED)
    second = optimize_lineups(assets, constraints, ForecastStrategy.BALANCED)

    # Assert
    assert first == second
    assert first[0].lineup.driver_ids == (1, 2, 3, 4, 5)
    assert first[0].lineup.constructor_ids == (7, 8)
    assert first[0].p10 != sum(asset.p10 for asset in (*drivers, *constructors[:2]))
    assert first[0].median == 122.64
    assert first[0].median != first[0].expected
    assert all(validate_lineup(item.lineup, assets, constraints).is_legal for item in first)


def test_optimizer_honors_locked_and_excluded_assets() -> None:
    # Arrange
    assets = tuple(
        [_asset(index, AssetKind.DRIVER, 50, 20 - index) for index in range(1, 7)]
        + [_asset(index, AssetKind.CONSTRUCTOR, 100, 20 - index) for index in range(7, 10)]
    )
    constraints = LineupConstraints(
        budget_tenths=500,
        locked_ids=frozenset({6, 9}),
        excluded_ids=frozenset({1, 7}),
    )

    # Act
    results = optimize_lineups(assets, constraints, ForecastStrategy.AGGRESSIVE)

    # Assert
    assert results
    assert all({6, 9}.issubset(item.lineup.all_ids) for item in results)
    assert all(not {1, 7}.intersection(item.lineup.all_ids) for item in results)


def test_personal_search_prefers_one_free_swap_to_two_lower_net_swaps():
    drivers = tuple(_asset(i, AssetKind.DRIVER, 50, pts)
                    for i, pts in enumerate([20, 20, 20, 12, 8, 18, 16], 1))
    teams = tuple(_asset(i, AssetKind.CONSTRUCTOR, 100, 20) for i in (8, 9))
    constraints = LineupConstraints(
        current_ids=frozenset({1, 2, 3, 4, 5, 8, 9}), free_transfers=1,
    )
    best = optimize_lineups((*drivers, *teams), constraints, ForecastStrategy.BALANCED)[0]
    assert best.lineup.driver_ids == (1, 2, 3, 4, 6)
    assert best.expected == 130


def _asset(
    asset_id: int,
    kind: AssetKind,
    price: int,
    expected: float,
) -> CandidateAsset:
    return CandidateAsset(
        asset_id=asset_id,
        name=f"Asset {asset_id}",
        kind=kind,
        price_tenths=price,
        expected=expected,
        p10=expected - 5,
        p90=expected + 8,
        volatility=4,
        negative_probability=0.05,
    )

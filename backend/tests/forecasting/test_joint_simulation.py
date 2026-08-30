from app.domain.assets import AssetKind
from app.forecasting.joint_simulation import simulate_lineup_distribution
from app.optimization.models import CandidateAsset


def test_joint_lineup_simulation_is_deterministic_and_not_quantile_sum() -> None:
    # Arrange
    assets = (
        _asset(1, 20, 8),
        _asset(2, 15, 6),
    )

    # Act
    first = simulate_lineup_distribution(assets, seed=2026)
    second = simulate_lineup_distribution(assets, seed=2026)

    # Assert
    assert first == second
    assert first.p10 < first.expected < first.p90
    assert first.p10 != sum(asset.p10 for asset in assets)
    assert first.p90 != sum(asset.p90 for asset in assets)


def _asset(asset_id: int, expected: float, volatility: float) -> CandidateAsset:
    return CandidateAsset(
        asset_id=asset_id,
        name=f"Asset {asset_id}",
        kind=AssetKind.DRIVER,
        price_tenths=100,
        expected=expected,
        p10=expected - volatility,
        p90=expected + volatility,
        volatility=volatility,
        negative_probability=0.05,
    )

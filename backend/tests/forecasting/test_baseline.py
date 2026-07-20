from app.domain.assets import AssetKind
from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy


def test_balanced_forecast_uses_recent_form_and_season_baseline() -> None:
    # Arrange
    asset = ForecastInput(
        asset_id=1,
        name="Test Driver",
        kind=AssetKind.DRIVER,
        price_tenths=100,
        round_scores=(10, 20, 30),
        price_changes_tenths=(1, 2, 3),
    )

    # Act
    forecast = forecast_asset(asset, ForecastStrategy.BALANCED, seed=42)

    # Assert
    assert forecast.expected == 21.95
    assert forecast.p10 <= forecast.median <= forecast.p90
    assert 0 <= forecast.negative_probability <= 1
    assert forecast.confidence == "medium"
    assert [factor.code for factor in forecast.explanations[:2]] == [
        "recent_form",
        "season_baseline",
    ]


def test_same_seed_produces_identical_simulation() -> None:
    # Arrange
    asset = ForecastInput(
        asset_id=7,
        name="Stable Driver",
        kind=AssetKind.DRIVER,
        price_tenths=80,
        round_scores=(12, 14, 13, 15),
        price_changes_tenths=(0, 1, 0, 1),
    )

    # Act
    first = forecast_asset(asset, ForecastStrategy.STABLE, seed=2026)
    second = forecast_asset(asset, ForecastStrategy.STABLE, seed=2026)

    # Assert
    assert first == second


def test_insufficient_history_is_low_confidence_with_wider_interval() -> None:
    # Arrange
    asset = ForecastInput(
        asset_id=9,
        name="Rookie",
        kind=AssetKind.DRIVER,
        price_tenths=40,
        round_scores=(5,),
        price_changes_tenths=(0,),
    )

    # Act
    forecast = forecast_asset(asset, ForecastStrategy.BALANCED, seed=1)

    # Assert
    assert forecast.confidence == "low"
    assert forecast.p90 - forecast.p10 >= 15

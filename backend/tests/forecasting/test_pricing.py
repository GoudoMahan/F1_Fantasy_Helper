from app.forecasting.pricing import predict_price_direction


def test_price_probabilities_sum_to_one() -> None:
    # Arrange and Act
    forecast = predict_price_direction((1, 2, 3), performance_momentum=10)

    # Assert
    total = forecast.up_probability + forecast.stay_probability + forecast.down_probability
    assert round(total, 8) == 1
    assert forecast.up_probability > forecast.down_probability
    assert forecast.confidence == "medium"


def test_stronger_performance_does_not_reduce_up_probability() -> None:
    # Arrange and Act
    weaker = predict_price_direction((0, 0, 0), performance_momentum=-5)
    stronger = predict_price_direction((0, 0, 0), performance_momentum=15)

    # Assert
    assert stronger.up_probability >= weaker.up_probability


def test_short_history_lowers_price_confidence() -> None:
    # Arrange and Act
    forecast = predict_price_direction((2,), performance_momentum=10)

    # Assert
    assert forecast.confidence == "low"

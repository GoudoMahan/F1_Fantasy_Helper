from math import exp
from statistics import fmean

from app.forecasting.models import PriceDirectionForecast


def predict_price_direction(
    price_changes_tenths: tuple[int, ...],
    performance_momentum: float,
) -> PriceDirectionForecast:
    trend = fmean(price_changes_tenths[-3:]) if price_changes_tenths else 0.0
    signal = max(-3.0, min(3.0, trend / 3 + performance_momentum / 20))
    weights = (exp(signal), 1.5, exp(-signal))
    total = sum(weights)
    probabilities = tuple(round(weight / total, 8) for weight in weights)
    correction = round(1 - sum(probabilities), 8)
    confidence = _confidence(len(price_changes_tenths))
    return PriceDirectionForecast(
        up_probability=probabilities[0] + correction,
        stay_probability=probabilities[1],
        down_probability=probabilities[2],
        confidence=confidence,
    )


def performance_momentum(scores: tuple[int, ...]) -> float:
    if not scores:
        return 0.0
    return fmean(scores[-3:]) - fmean(scores)


def _confidence(history_size: int):
    if history_size >= 6:
        return "high"
    if history_size >= 3:
        return "medium"
    return "low"

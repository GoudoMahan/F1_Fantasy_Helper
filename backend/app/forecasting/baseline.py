from statistics import fmean, pstdev

from app.forecasting.models import (
    AssetForecast,
    ExplanationFactor,
    ForecastInput,
    ForecastStrategy,
)
from app.forecasting.simulation import simulate_score_distribution


def forecast_asset(
    asset: ForecastInput,
    strategy: ForecastStrategy,
    seed: int,
) -> AssetForecast:
    recent = _weighted_recent(asset.round_scores)
    season = fmean(asset.round_scores) if asset.round_scores else 0.0
    volatility = _volatility(asset.round_scores)
    expected = recent * 0.65 + season * 0.35
    expected += _strategy_adjustment(strategy, volatility)
    confidence = _confidence(len(asset.round_scores))
    simulation_volatility = volatility * _uncertainty_multiplier(confidence)
    p10, median, p90, negative, upside = simulate_score_distribution(
        expected,
        simulation_volatility,
        seed + asset.asset_id,
    )
    return AssetForecast(
        asset_id=asset.asset_id,
        name=asset.name,
        kind=asset.kind,
        price_tenths=asset.price_tenths,
        expected=round(expected, 2),
        median=median,
        p10=p10,
        p90=p90,
        volatility=round(simulation_volatility, 4),
        negative_probability=negative,
        upside_probability=upside,
        confidence=confidence,
        explanations=_explanations(recent, season, strategy),
    )


def _weighted_recent(scores: tuple[int, ...]) -> float:
    recent = scores[-3:]
    if not recent:
        return 0.0
    weights = (0.2, 0.3, 0.5)[-len(recent) :]
    total_weight = sum(weights)
    return sum(score * weight for score, weight in zip(recent, weights, strict=True)) / total_weight


def _volatility(scores: tuple[int, ...]) -> float:
    return max(pstdev(scores), 5.0) if len(scores) > 1 else 5.0


def _strategy_adjustment(strategy: ForecastStrategy, volatility: float) -> float:
    if strategy is ForecastStrategy.STABLE:
        return -0.15 * volatility
    if strategy is ForecastStrategy.AGGRESSIVE:
        return 0.10 * volatility
    return 0.0


def _confidence(history_size: int):
    if history_size >= 6:
        return "high"
    if history_size >= 3:
        return "medium"
    return "low"


def _uncertainty_multiplier(confidence: str) -> float:
    return {"low": 2.0, "medium": 1.3, "high": 1.0}[confidence]


def _explanations(
    recent: float,
    season: float,
    strategy: ForecastStrategy,
) -> tuple[ExplanationFactor, ...]:
    return (
        ExplanationFactor(code="recent_form", label="近三站状态", impact=round(recent * 0.65, 2)),
        ExplanationFactor(code="season_baseline", label="赛季基准", impact=round(season * 0.35, 2)),
        ExplanationFactor(code="strategy", label=f"{strategy.value} 策略", impact=0.0),
    )

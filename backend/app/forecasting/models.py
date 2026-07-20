from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from app.domain.assets import AssetKind


class ForecastStrategy(StrEnum):
    STABLE = "stable"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"


@dataclass(frozen=True, kw_only=True)
class ForecastInput:
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    round_scores: tuple[int, ...]
    price_changes_tenths: tuple[int, ...]


@dataclass(frozen=True, kw_only=True)
class ExplanationFactor:
    code: str
    label: str
    impact: float


@dataclass(frozen=True, kw_only=True)
class AssetForecast:
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    expected: float
    median: float
    p10: float
    p90: float
    volatility: float
    negative_probability: float
    upside_probability: float
    confidence: Literal["low", "medium", "high"]
    explanations: tuple[ExplanationFactor, ...]


@dataclass(frozen=True, kw_only=True)
class PriceDirectionForecast:
    up_probability: float
    stay_probability: float
    down_probability: float
    confidence: Literal["low", "medium", "high"]

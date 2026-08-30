import math
import random
from dataclasses import dataclass

from app.optimization.models import CandidateAsset

COMMON_SHOCK_LOADING = 0.35
SAMPLE_COUNT = 3_000


@dataclass(frozen=True, kw_only=True)
class LineupDistribution:
    expected: float
    p10: float
    median: float
    p90: float
    volatility: float


def simulate_lineup_distribution(
    assets: tuple[CandidateAsset, ...],
    seed: int,
) -> LineupDistribution:
    if not assets:
        raise ValueError("lineup simulation requires at least one asset")
    randomizer = random.Random(seed)
    idiosyncratic = math.sqrt(1 - COMMON_SHOCK_LOADING**2)
    samples = sorted(
        _sample_total(assets, randomizer, idiosyncratic) for _ in range(SAMPLE_COUNT)
    )
    expected = sum(asset.expected for asset in assets)
    return LineupDistribution(
        expected=round(expected, 4),
        p10=_percentile(samples, 0.10),
        median=_percentile(samples, 0.50),
        p90=_percentile(samples, 0.90),
        volatility=round(_joint_volatility(assets), 4),
    )


def _sample_total(
    assets: tuple[CandidateAsset, ...],
    randomizer: random.Random,
    idiosyncratic: float,
) -> float:
    common = randomizer.gauss(0, 1)
    return sum(
        asset.expected
        + asset.volatility
        * (COMMON_SHOCK_LOADING * common + idiosyncratic * randomizer.gauss(0, 1))
        for asset in assets
    )


def _joint_volatility(assets: tuple[CandidateAsset, ...]) -> float:
    common = COMMON_SHOCK_LOADING * sum(asset.volatility for asset in assets)
    independent = (1 - COMMON_SHOCK_LOADING**2) * sum(
        asset.volatility**2 for asset in assets
    )
    return math.sqrt(common**2 + independent)


def _percentile(samples: list[float], probability: float) -> float:
    index = round((len(samples) - 1) * probability)
    return round(samples[index], 4)

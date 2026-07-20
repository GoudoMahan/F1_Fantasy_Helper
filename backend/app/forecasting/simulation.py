import random


def simulate_score_distribution(
    expected: float,
    volatility: float,
    seed: int,
) -> tuple[float, float, float, float, float]:
    randomizer = random.Random(seed)
    samples = sorted(randomizer.gauss(expected, volatility) for _ in range(2_000))
    p10 = _percentile(samples, 0.10)
    median = _percentile(samples, 0.50)
    p90 = _percentile(samples, 0.90)
    negative = sum(sample < 0 for sample in samples) / len(samples)
    upside = sum(sample > expected + volatility for sample in samples) / len(samples)
    return tuple(round(value, 4) for value in (p10, median, p90, negative, upside))


def _percentile(samples: list[float], probability: float) -> float:
    index = round((len(samples) - 1) * probability)
    return samples[index]

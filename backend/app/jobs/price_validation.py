"""Validate empirical price distributions from prior rounds only, outside live forecasts."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from statistics import fmean, median

from app.jobs.price_replay import Result, direction, parse_result, signals


@dataclass(frozen=True)
class Estimate:
    probabilities: tuple[float, float, float]  # down, unchanged, up
    expected_m: float
    median_m: float
    samples: int


def estimate(changes: list[int], price: int) -> Estimate:
    # Observed 2026 bounds, in tenths of a million. Not an official pricing formula.
    bounded = [max(30 - price, min(340 - price, change)) for change in changes]
    counts = Counter(direction(change) for change in bounded)
    # Add one observation per feasible direction to avoid claiming certainty.
    weights = (counts[-1] + (price > 30), counts[0] + 1, counts[1] + (price < 340))
    total = sum(weights)
    return Estimate(
        probabilities=(weights[0] / total, weights[1] / total, weights[2] / total),
        expected_m=fmean(bounded) / 10 if bounded else 0.0,
        median_m=median(bounded) / 10 if bounded else 0.0,
        samples=len(changes),
    )


def replay(rows: list[dict[str, str]], first_round: int = 15):
    histories: dict[str, list[Result]] = defaultdict(list)
    last_round = {}
    observed = defaultdict(list)

    def round_number(row):
        return int(row["round"])

    for number, group in groupby(sorted(rows, key=round_number), round_number):
        pending = []
        for row in group:
            asset, kind = row["asset_id"], row["kind"]
            if last_round.get(asset) == number:
                raise ValueError(f"Duplicate asset {asset} in round {number}")
            current = parse_result(row)
            history = histories[asset]
            if last_round.get(asset) != number - 1:
                history.clear()
            if history and current.price - current.change != history[-1].price:
                history.clear()
            if len(history) == 2:
                latest = history[-1]
                method = "points_per_m" if kind == "driver" else "persist"
                key = (kind, signals(history)[method])
                if number >= first_round:
                    yield kind, estimate(observed[key], latest.price), current.change
                pending.append((key, current.change))
            if not history:
                current = Result(current.points, current.price, 0)
            histories[asset] = [*history[-1:], current]
            last_round[asset] = number
        for key, change in pending:
            observed[key].append(change)


def main() -> None:
    data = Path(__file__).resolve().parents[3] / "docs/research/2026/rounds.csv"
    with data.open(encoding="utf-8-sig", newline="") as stream:
        results = list(replay(list(csv.DictReader(stream))))
    for kind in ("driver", "constructor"):
        errors, median_errors, brier, hits = [], [], [], 0
        for category, prediction, delta in results:
            if category != kind:
                continue
            probabilities = prediction.probabilities
            actual = direction(delta) + 1
            hits += max((1, 2, 0), key=probabilities.__getitem__) == actual
            errors.append(abs(prediction.expected_m - delta / 10))
            median_errors.append(abs(prediction.median_m - delta / 10))
            brier.append(sum((p - (i == actual)) ** 2 for i, p in enumerate(probabilities)))
        print(kind, f"{hits}/{len(errors)} mean_MAE={fmean(errors):.3f}M",
              f"median_MAE={fmean(median_errors):.3f}M Brier={fmean(brier):.3f}")


if __name__ == "__main__":
    main()

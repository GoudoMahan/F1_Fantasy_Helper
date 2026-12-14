"""Offline final-results simulation. Never writes to the live forecast cache."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from statistics import median

from app.forecasting.pricing import performance_momentum, predict_price_direction


@dataclass(frozen=True)
class Result:
    points: int
    price: int
    change: int


def direction(value: int) -> int:
    return (value > 0) - (value < 0)


def signals(history: list[Result]) -> dict[str, int]:
    previous, latest = history[-2:]
    model = predict_price_direction(
        tuple(row.change for row in history),
        performance_momentum(tuple(row.points for row in history)),
    )
    probabilities = {0: model.stay_probability, 1: model.up_probability, -1: model.down_probability}
    return {
        "momentum": max(probabilities, key=probabilities.get),
        "persist": direction(latest.change),
        "points_per_m": 1 if 5 * (latest.points + previous.points) >= latest.price else -1,
    }


def parse_result(row: dict[str, str]) -> Result:
    return Result(
        int(row["points"]), int(Decimal(row["price_M"]) * 10),
        int(Decimal(row["feed_delta_M"]) * 10),
    )


def evaluate(path: Path, first_round: int = 15) -> dict:
    histories = defaultdict(list)
    last_round = {}
    errors = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = sorted(csv.DictReader(stream), key=lambda row: int(row["round"]))
    for row in rows:
        number, asset = int(row["round"]), row["asset_id"]
        current = parse_result(row)
        history = histories[asset]
        if last_round.get(asset) != number - 1:
            history.clear()
        if number >= first_round and len(history) >= 2:
            # Only historical values enter the forecast, including the typical move size.
            guesses = signals(history)
            size = median(abs(item.change) for item in history)
            if current.price - current.change == history[-1].price:
                for method, guess in guesses.items():
                    errors[row["kind"], method].append((
                        guess == direction(current.change), abs(guess * size - current.change) / 10,
                    ))
        if not history or current.price - current.change != history[-1].price:
            history.clear()
            # Initial listing and repricing are not market returns.
            current = Result(current.points, current.price, 0)
        history.append(current)
        last_round[asset] = number
    return {
        key: (len(values), sum(hit for hit, _ in values),
              round(sum(error for _, error in values) / len(values), 3))
        for key, values in errors.items()
    }


if __name__ == "__main__":
    data = Path(__file__).resolve().parents[3] / "docs/research/2026/rounds.csv"
    print("kind method observations correct MAE_M")
    for key, metrics in sorted(evaluate(data).items()):
        print(*key, *metrics)

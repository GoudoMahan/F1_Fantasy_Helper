"""Offline comparison of 2026 points, pricing and transfer decisions."""


import csv
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import fmean, pstdev

from app.domain.assets import AssetKind
from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.forecasting.opening_2026 import VOLATILITY, Call, opening
from app.forecasting.pricing import performance_momentum, predict_price_direction
from app.jobs.price_replay import direction, parse_result, signals
from app.optimization.replay_selection import Pick, choose


@dataclass(frozen=True)
class Actual:
    asset_id: int
    kind: AssetKind
    points: int
    price: int
    change: int


@dataclass(frozen=True)
class Observation:
    number: int
    name: str
    actual: int
    direction: int | None
    base: Call
    candidate: Call


@dataclass(frozen=True)
class Decision:
    number: int
    hold: int | None
    base: int | None
    joint: int | None
    candidate: int | None
    pick: Pick

    @property
    def delta(self):
        if self.hold is None or self.candidate is None:
            return None
        return self.candidate - self.hold


Rounds = dict[int, dict[str, Actual]]


def load_rounds() -> Rounds:
    path = Path(__file__).resolve().parents[3] / "docs/research/2026/rounds.csv"
    data: Rounds = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            board = data.setdefault(int(row["round"]), {})
            value = parse_result(row)
            if row["name"] in board:
                raise ValueError("Duplicate asset")
            board[row["name"]] = Actual(
                int(row["asset_id"]), AssetKind(row["kind"]),
                value.points, value.price, value.change,
            )
    for board in data.values():
        if Counter(x.kind for x in board.values()) != {"driver": 22, "constructor": 11}:
            raise ValueError("Incomplete round")
    if set(data) != set(range(1, 24)):
        raise ValueError("Incomplete season")
    return data


def calls(data: Rounds, target: int) -> dict[str, dict[str, Call]]:
    prior = opening()
    if target == 1:
        return {"base": prior, "candidate": prior}
    base, candidate = {}, {}
    for name, latest in data[target - 1].items():
        rows = [data[i][name] for i in range(1, target) if name in data[i]]
        scores = tuple(x.points for x in rows)
        model = ForecastInput(
            asset_id=latest.asset_id, kind=latest.kind, name=name, price_tenths=latest.price,
            round_scores=scores, price_changes_tenths=tuple(x.change for x in rows),
        )
        pred = forecast_asset(model, ForecastStrategy.BALANCED, 2026 + target * 1000)
        risk = 0.15 * pred.volatility + 5 * pred.negative_probability
        price = predict_price_direction(model.price_changes_tenths, performance_momentum(scores))
        probabilities = {
            0: price.stay_probability, 1: price.up_probability, -1: price.down_probability,
        }
        guess = max(probabilities, key=probabilities.__getitem__)
        base[name] = Call(
            latest.kind, latest.price, pred.expected, risk, guess, pred.p10, pred.p90,
        )
        # Three pseudo-starts for the price prior, progressively displaced by results.
        n = len(rows)
        initial = prior[name].expected if name in prior else fmean(scores)
        mean = (sum(scores) + 3 * initial) / (n + 3)
        center = round((mean + pred.expected) / 2, 2)
        spread = ((n * pstdev(scores)**2 + 3 * VOLATILITY[latest.kind]**2) / (n + 3))**0.5
        continuous = (
            target > 2 and name in data[target - 2]
            and latest.price - latest.change == data[target - 2][name].price
        )
        if continuous:
            method = "points_per_m" if latest.kind == AssetKind.DRIVER else "persist"
            guess = signals(rows)[method]
        if (latest.price == 30 and guess < 0) or (latest.price == 340 and guess > 0):
            guess = 0
        candidate[name] = replace(
            base[name], expected=center, direction=guess,
            p10=center - 1.28155 * spread, p90=center + 1.28155 * spread,
        )
    return {"base": base, "candidate": candidate}


def settle(pick: Pick, actual: dict[str, Actual], board: dict[str, Call]) -> int | None:
    for name in pick.names:
        if name not in actual or name not in board:
            return None
        if actual[name].price - actual[name].change != board[name].price:
            return None
    return sum(actual[n].points for n in pick.names) + actual[pick.boost].points - pick.fee


def replay(data: Rounds):
    observations, decisions = [], []
    held = None
    cash, free = 1000, 2
    for number in sorted(data):
        forecasts = calls(data, number)
        base, candidate = forecasts["base"], forecasts["candidate"]
        if held and not set(held.names).issubset(base):
            # Cannot value a delisted holding. Do not invent a forced sale price.
            held, cash, free = None, 1000, 2
        names = held.names if held else ()
        budget = cash + sum(base[name].price for name in names)
        selected = [
            choose(board, budget, joint=joint, held=names, free=free)
            for board, joint in ((base, False), (base, True), (candidate, True))
        ]
        actual = data[number]
        for name, estimate in base.items():
            if name not in actual:
                continue
            result = actual[name]
            continuous = number > 1 and result.price - result.change == estimate.price
            observations.append(Observation(
                number, name, result.points, direction(result.change) if continuous else None,
                estimate, candidate[name],
            ))
        values = [settle(p, actual, base) for p in selected]
        keep = settle(held, actual, base) if held else None
        decisions.append(Decision(number, keep, *values, selected[2]))
        if values[0] is None or (held and keep is None):
            held, cash, free = None, 1000, 2
            continue
        changes = len(set(selected[0].names) - set(names))
        free = 3 if held and changes < free else 2
        cash = budget - selected[0].cost
        held = replace(selected[0], fee=0)
    return observations, decisions


def metrics(rows: list[Observation], method: str) -> str:
    predictions = [getattr(row, method) for row in rows]
    pairs = list(zip(rows, predictions, strict=True))
    errors = [p.expected - r.actual for r, p in pairs]
    covered = sum(p.p10 <= r.actual <= p.p90 for r, p in pairs)
    prices = [r.direction == p.direction for r, p in pairs if r.direction is not None]
    return (
        f"{len(rows)} {fmean(map(abs, errors)):.3f} {fmean(errors):+.3f} "
        f"{covered/len(rows):.2%} {fmean(p.p90-p.p10 for p in predictions):.2f} "
        f"{sum(prices)}/{len(prices)}"
    )


def main() -> None:
    rows, decisions = replay(load_rounds())
    print("window kind method N MAE bias coverage width price_hits")
    print("R1 ALL opening", metrics([r for r in rows if r.number == 1], "base"))
    for start, end in ((2, 23), (2, 14), (15, 23)):
        window = [r for r in rows if start <= r.number <= end]
        for kind in ("all", "driver", "constructor"):
            group = [r for r in window if kind == "all" or r.base.kind == kind]
            for method in ("base", "candidate"):
                print(f"R{start}-{end}", kind, method, metrics(group, method))
    print("round hold base joint candidate delta cost fee boost assets")
    for d in decisions:
        print(d.number, d.hold, d.base, d.joint, d.candidate, d.delta,
              d.pick.cost / 10, d.pick.fee, d.pick.boost, "|".join(d.pick.names), sep=";")
    common = [
        d for d in decisions if None not in (d.hold, d.base, d.joint, d.candidate)
    ]
    for key in ("hold", "base", "joint", "candidate"):
        print(key, len(common), sum(getattr(d, key) for d in common))
    for key in ("hold", "base", "joint"):
        diffs = [d.candidate - getattr(d, key) for d in common]
        if diffs:
            print("vs", key, sum(diffs), "without best", sum(diffs)-max(diffs),
                  "wins", sum(x > 0 for x in diffs), "ties", diffs.count(0))


if __name__ == "__main__":
    main()

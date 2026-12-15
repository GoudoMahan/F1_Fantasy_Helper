"""Paired one- and two-round policy checks on the baseline's holdings, offline."""

import csv
import sys
from dataclasses import dataclass, replace

from app.domain.assets import AssetKind
from app.forecasting.opening_2026 import Call
from app.jobs.season_comparison import Actual, Rounds, calls, load_rounds, settle
from app.optimization.replay_selection import Pick, choose
from app.services.budget_projections import Point, project

Board = dict[str, Call]


@dataclass(frozen=True)
class Wallet:
    held: Pick | None = None
    cash: int = 1000
    free: int = 2

    @property
    def names(self):
        return self.held.names if self.held else ()

    def budget(self, board: Board) -> int:
        return self.cash + sum(board[n].price for n in self.names)

    def select(self, board: Board) -> Pick:
        return choose(board, self.budget(board), joint=False, held=self.names, free=self.free)

    def advance(self, pick: Pick, board: Board) -> "Wallet":
        swaps = len(set(pick.names) - set(self.names))
        free = 3 if self.held and swaps < self.free else 2
        return Wallet(replace(pick, fee=0), self.budget(board) - pick.cost, free)


def growth_forecast(data: Rounds, target: int) -> dict[str, float]:
    if target < 4 or target == 23:
        return {}
    rows = [
        Point(i, x.asset_id, x.kind, x.price, x.points, x.change)
        for i in range(1, target) for x in data[i].values()
    ]
    changes = {p.asset_id: p.changes_tenths[0] for p in project(rows, target - 1)
               if p.samples[0] >= 5}
    return {n: changes[x.asset_id] for n, x in data[target - 1].items()
            if x.asset_id in changes}


def reboost(pick: Pick, estimates: Board) -> Pick:
    drivers = (n for n in pick.names if estimates[n].kind == AssetKind.DRIVER)
    return replace(pick, boost=max(drivers, key=lambda n: estimates[n].expected))


def value(pick: Pick, board: Board) -> float:
    return (sum(board[n].expected - board[n].risk for n in pick.names)
            + board[pick.boost].expected - pick.fee)


def decide(
    board: Board, candidate: Board, wallet: Wallet, growth: dict[str, float],
) -> dict[str, Pick]:
    base = wallet.select(board)
    if not wallet.held:
        return {"base": base}
    hold = replace(wallet.held, cost=wallet.budget(board) - wallet.cash, fee=0)
    keep = reboost(hold, board)
    hurdle = base if value(base, board) - value(keep, board) >= 5 else keep
    funded = base
    if growth:
        # 2 points per million. Leave both purchase prices and boost ranking unchanged.
        adjusted = {n: replace(x, risk=x.risk - growth.get(n, 0) / 5) for n, x in board.items()}
        trial = wallet.select(adjusted)
        if value(trial, board) >= value(base, board) - 5:
            funded = trial
    return {
        "base": base, "hold": hold, "reboost": keep, "hurdle": hurdle,
        "smooth": reboost(base, candidate), "growth": funded,
    }


def followup(wallet: Wallet, board: Board, actual: dict[str, Actual]) -> int | None:
    pick = wallet.select(board)
    if wallet.held and settle(wallet.held, actual, board) is None:
        return None
    return settle(pick, actual, board)


def ledger(data: Rounds, initial_m: int = 100):
    start = Wallet(cash=initial_m * 10)
    wallet = start
    forecasts = calls(data, 1)
    for number in sorted(data):
        board = forecasts["base"]
        if not set(wallet.names).issubset(board):
            wallet = start
        picks = decide(board, forecasts["candidate"], wallet, growth_forecast(data, number))
        actual = data[number]
        scores = {k: settle(p, actual, board) for k, p in picks.items()}
        # Only after fixing every decision can we see this result and plan the next race.
        forecasts = calls(data, number + 1) if number + 1 in data else None
        next_scores = {}
        for key, pick in picks.items():
            after = wallet.advance(pick, board)
            net = scores[key]
            budget = total = None
            if net is not None and forecasts:
                market = forecasts["base"]
                budget = after.budget(market) / 10
                if after not in next_scores:
                    next_scores[after] = followup(after, market, data[number + 1])
                second = next_scores[after]
                if second is not None:
                    total = net + second
            yield {
                "initial_m": initial_m, "round": number, "policy": key, "boost": pick.boost,
                "available_m": wallet.budget(board) / 10, "free": wallet.free,
                "transfers": len(set(pick.names) - set(wallet.names)) if wallet.held else None,
                "fee": pick.fee, "expected_net_risk_adjusted": round(value(pick, board), 2),
                "net": net, "cash_m": after.cash / 10, "next_free": after.free,
                "next_budget_m": budget, "two_round_net": total,
                "assets": "|".join(pick.names),
            }
        if scores["base"] is None or (wallet.held and scores["hold"] is None):
            wallet = start
        else:
            wallet = wallet.advance(picks["base"], board)


def main() -> None:
    data = load_rounds()
    rows = [row for initial in (95, 100, 105) for row in ledger(data, initial)]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()

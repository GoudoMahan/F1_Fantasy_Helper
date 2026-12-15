"""Exact single-week selection for the offline, balanced model comparison."""

from dataclasses import dataclass

from app.domain.assets import AssetKind
from app.forecasting.opening_2026 import Call
from app.optimization.search import transfer_cost


@dataclass(frozen=True)
class Pick:
    names: tuple[str, ...]
    boost: str
    cost: int
    fee: int


def choose(
    board: dict[str, Call], budget: int, *, joint: bool,
    held: tuple[str, ...] = (), free: int = 2,
) -> Pick:
    # Visit highest expected drivers first. The first selected driver always gets 2x.
    # Equal count, cost and transfer count imply the same feasible continuations.
    states = {(0, 0, 0, 0): (0.0, ())}
    order = sorted(board, key=lambda name: (-board[name].expected, name))
    for name in order:
        item = board[name]
        driver = item.kind == AssetKind.DRIVER
        for (nd, nt, cost, swaps), (score, names) in list(states.items()):
            new_cost = cost + item.price
            if (nd == 5 if driver else nt == 2) or new_cost > budget:
                continue
            transfers = swaps + int(bool(held) and name not in held)
            bonus = item.expected if joint and driver and nd == 0 else 0.0
            key = (nd + int(driver), nt + int(not driver), new_cost, transfers)
            new_score = score + item.expected - item.risk + bonus
            if key not in states or new_score > states[key][0]:
                states[key] = new_score, (*names, name)

    best = None
    high = float("-inf")
    for (nd, nt, cost, swaps), (score, names) in states.items():
        fee = transfer_cost(swaps, free)
        if nd == 5 and nt == 2 and score - fee > high:
            high = score - fee
            boost = next(n for n in names if board[n].kind == AssetKind.DRIVER)
            best = Pick(tuple(sorted(names)), boost, cost, fee)
    if best is None:
        raise ValueError("No legal lineup at this budget")
    return best

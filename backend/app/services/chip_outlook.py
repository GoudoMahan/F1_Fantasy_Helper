"""Compare single-chip counterfactuals using only results through the cutoff."""

from collections import defaultdict
from functools import cache

from app.domain.assets import AssetKind
from app.forecasting.baseline import forecast_asset
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.optimization.search import transfer_cost
from app.services.budget_projections import project


def compare_paths(initial, budget, free, constructors, prices, scores, used):
    @cache
    def step(index, held, cash, allowance, chip):
        values = scores[index]
        costs = prices[index]
        unlimited = chip == "limitless"
        waived = unlimited or chip == "wildcard"
        funds = cash + sum(costs[i] for i in held)

        def evaluate(lineup):
            drivers = sorted((values[i] for i in lineup - constructors), reverse=True)
            bonus = drivers[0]
            if chip == "x3_boost":
                bonus += drivers[0] + drivers[1]
            fee = 0 if waived else transfer_cost(len(lineup - held), allowance)
            return sum(values[i] for i in lineup) + bonus - fee

        # Local search: accept only strictly improving, affordable same-kind swaps.
        chosen = held
        best = evaluate(held)
        while True:
            before = chosen
            remaining = funds - sum(costs[i] for i in before)
            for out in sorted(before):
                for incoming in sorted(values.keys() - before):
                    if (out in constructors) != (incoming in constructors):
                        continue
                    if not unlimited and costs[incoming] > remaining + costs[out]:
                        continue
                    candidate = before - {out} | {incoming}
                    score = evaluate(candidate)
                    if score > best + 1e-8:
                        chosen, best = candidate, score
            if before == chosen:
                break
        retained = held if unlimited else chosen
        next_cash = funds - sum(costs[i] for i in retained)
        next_free = 2 if waived or len(chosen - held) >= allowance else 3
        return best, funds, retained, next_cash, next_free

    def path(chip=None, when=None):
        held, allowance = initial, free
        cash = budget - sum(prices[0][i] for i in held)
        total, budgets = 0, []
        for index in range(len(scores)):
            points, funds, held, cash, allowance = step(
                index, held, cash, allowance, chip if when == index else None
            )
            total += points
            budgets.append(funds)
        return round(total, 2), budgets

    baseline, _ = path()
    options = []
    for chip in ("wildcard", "limitless", "x3_boost"):
        if chip in used:
            continue
        now, budgets = path(chip, 0)
        later, index = max(
            ((path(chip, i)[0], i) for i in range(1, len(scores))),
            key=lambda item: item[0], default=(baseline, None),
        )
        options.append(dict(chip=chip, budgets=budgets, now_gain=round(now - baseline, 2),
                            later_gain=round(max(0, later - baseline), 2),
                            later_round=index if later > baseline else None))
    return options


def outlook(calendar, history, team, now):
    if not history:
        return None
    latest, rows = history
    events = calendar.events
    historical = now >= events[-1].lock_at or latest >= events[-1].round_number
    cutoff = latest - 3 if historical else latest
    future = [e for e in events if e.round_number > cutoff][:3]
    if cutoff < 3 or not future or (not historical and now >= future[0].lock_at):
        return None
    by_asset = defaultdict(list)
    for row in sorted(rows, key=lambda item: item.number):
        if row.number <= cutoff:
            by_asset[row.asset_id].append(row)
    active = {i: data for i, data in by_asset.items() if data[-1].number == cutoff}
    held = frozenset(team.asset_ids)
    if len(active) != 33 or not held.issubset(active):
        return None
    projections = {p.asset_id: p for p in project(rows, cutoff)}
    prices = [{i: data[-1].price for i, data in active.items()}]
    if sum(prices[0][i] for i in held) > team.budget_tenths:
        return None
    for j in range(len(future) - 1):
        prices.append({
            i: price + (round(projections[i].changes_tenths[j])
                        if i in projections and projections[i].samples[j] >= 5 else 0)
            for i, price in prices[0].items()
        })
    sessions = {event.round_number: event.lock_session for event in events}
    scores = []
    for event in future:
        values = {}
        for i, data in active.items():
            matching = [p for p in data if sessions[p.number] == event.lock_session]
            sample = matching if len(matching) >= 3 else data
            asset = ForecastInput(
                asset_id=i, name=str(i), kind=AssetKind(data[-1].kind),
                price_tenths=data[-1].price, round_scores=tuple(p.points for p in sample),
                price_changes_tenths=tuple(p.change for p in sample),
            )
            values[i] = forecast_asset(asset, ForecastStrategy.BALANCED, 42).expected
        scores.append(values)
    teams = {i for i, data in active.items() if data[-1].kind == "constructor"}
    options = compare_paths(held, team.budget_tenths, team.free_transfers, teams,
                            prices, scores, team.used_chips)
    rounds = [event.round_number for event in future]
    for option in options:
        if option["later_round"] is not None:
            option["later_round"] = rounds[option["later_round"]]
    return dict(through_round=cutoff, historical=historical, rounds=rounds, options=options)

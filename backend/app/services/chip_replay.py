"""Independent hindsight comparisons, never used as pre-lock forecasts."""

from collections import defaultdict
from datetime import datetime
from functools import cache
from itertools import combinations

from sqlalchemy.orm import Session

from app.domain.personal_teams import PersonalTeam
from app.optimization.search import transfer_cost
from app.seed.import_2026 import load_event_calendar
from app.services.budget_projections import Point, final_points
from app.services.chip_outlook import outlook


def _opening(row: Point) -> int:
    return row.price - row.change


def best_scores(
    rows: list[Point], held: set[int], budget: int, free: int,
) -> tuple[int, int, int, int] | None:
    # A zero opening price denotes a new listing, not a free asset.
    priced = [row for row in rows if _opening(row) > 0]
    current = [row for row in priced if row.asset_id in held]
    if len(current) != 7 or sum(map(_opening, current)) > budget:
        return None
    drivers = sorted((row for row in priced if row.kind == "driver"),
                     key=lambda row: -row.points)
    teams = [row for row in priced if row.kind == "constructor"]
    pairs = [
        (_opening(a) + _opening(b), a.points + b.points,
         int(a.asset_id not in held) + int(b.asset_id not in held))
        for a, b in combinations(teams, 2)
    ]
    if len(drivers) < 5 or not pairs:
        return None
    limitless = sum(d.points for d in drivers[:5]) + drivers[0].points + max(p[1] for p in pairs)

    @cache
    def team_scores(cash: int, swaps: int) -> tuple[int, int] | None:
        eligible = [(pts, pts - transfer_cost(swaps + count, free))
                    for price, pts, count in pairs if price <= cash]
        if not eligible:
            return None
        return max(x[0] for x in eligible), max(x[1] for x in eligible)

    normal = wildcard = triple = float("-inf")
    cheapest = min(p[0] for p in pairs)
    for group in combinations(drivers, 5):
        cash = budget - sum(map(_opening, group))
        if cash < cheapest:
            continue
        scores = team_scores(cash, sum(d.asset_id not in held for d in group))
        if scores is None:
            continue
        # Combinations preserve descending score order. Normal already includes 2x.
        points = sum(d.points for d in group) + group[0].points
        normal = max(normal, points + scores[1])
        wildcard = max(wildcard, points + scores[0])
        triple = max(triple, points + scores[1] + group[0].points + group[1].points)
    if normal == float("-inf"):
        return None
    return normal, wildcard - normal, limitless - normal, triple - normal


def replay(session: Session, team: PersonalTeam, now: datetime) -> dict:
    calendar = load_event_calendar()
    history = final_points(session, now, calendar.season)
    grouped = defaultdict(list)
    if history:
        for row in history[1]:
            grouped[row.number].append(row)
    rounds = []
    for event in calendar.events:
        rows = grouped[event.round_number]
        if event.round_number == 1 or len(rows) != 33:
            continue
        scores = best_scores(rows, set(team.asset_ids), team.budget_tenths, team.free_transfers)
        if scores is not None:
            base, wildcard, limitless, triple = scores
            rounds.append(dict(round_number=event.round_number, event_name=event.event_name,
                               base=base, wildcard=wildcard, limitless=limitless, x3_boost=triple))
    return {"season": calendar.season, "rounds": rounds,
            "outlook": outlook(calendar, history, team, now)}

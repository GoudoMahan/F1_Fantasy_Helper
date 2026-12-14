"""Read-only, empirical changes for unchanged holdings over one to three rounds."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot
from app.seed.import_2026 import load_event_calendar


@dataclass(frozen=True)
class Point:
    number: int
    asset_id: int
    kind: str
    price: int
    points: int
    change: int


@dataclass(frozen=True)
class Projection:
    asset_id: int
    price_tenths: int
    changes_tenths: tuple[float, ...]
    samples: tuple[int, ...]


def _signal(previous: Point, current: Point) -> tuple[str, int]:
    if current.kind == "driver":
        rising = 5 * (previous.points + current.points) >= current.price
        return current.kind, 1 if rising else -1
    return current.kind, (current.change > 0) - (current.change < 0)


def _continuous(a: Point, b: Point) -> bool:
    return b.number == a.number + 1 and b.price - b.change == a.price


def project(rows: list[Point], cutoff: int) -> list[Projection]:
    histories = defaultdict(list)
    for row in rows:
        if row.number <= cutoff:
            histories[row.asset_id].append(row)
    groups = defaultdict(lambda: [[], [], []])
    active = []
    for history in histories.values():
        history.sort(key=lambda point: point.number)
        for i, current in enumerate(history):
            if not i or not _continuous(history[i - 1], current):
                continue
            group = groups[_signal(history[i - 1], current)]
            if current.number == cutoff:
                active.append((current, group))
            for j in range(i + 1, min(i + 4, len(history))):
                if not _continuous(history[j - 1], history[j]):
                    break
                group[j - i - 1].append(history[j].price - current.price)

    # Finish collecting all assets before reading a group's medians.
    return [
        Projection(
            asset_id=current.asset_id,
            price_tenths=current.price,
            changes_tenths=tuple(
                max(30 - current.price, min(340 - current.price, median(values)))
                if values else 0 for values in group
            ),
            samples=tuple(len(values) for values in group),
        )
        for current, group in active
    ]


def final_points(session: Session, now: datetime, season: int) -> tuple[int, list[Point]] | None:
    # Choose one complete final feed per round, never a union of different lineups.
    sources = session.execute(
        select(Event.round_number, SourceSnapshot.id)
        .select_from(Event)
        .join(Season, Season.id == Event.season_id)
        .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
        .where(
            Season.year == season,
            SourceSnapshot.parse_status == "complete",
            SourceSnapshot.snapshot_phase == "final",
            SourceSnapshot.fetched_at <= now,
        )
        .order_by(SourceSnapshot.fetched_at, SourceSnapshot.id)
    )
    latest = {number: source for number, source in sources}
    if not latest:
        return None
    rows = session.execute(
        select(
            Event.round_number, AssetSnapshot.asset_id, AssetRecord.kind,
            AssetSnapshot.price_tenths, AssetSnapshot.round_points,
            AssetSnapshot.round_change_tenths,
        )
        .select_from(AssetSnapshot)
        .join(Event, Event.id == AssetSnapshot.event_id)
        .join(AssetRecord, AssetRecord.id == AssetSnapshot.asset_id)
        .where(
            AssetSnapshot.source_snapshot_id.in_(latest.values()),
            AssetSnapshot.round_points.is_not(None),
        )
        .order_by(AssetSnapshot.asset_id, Event.round_number)
    )
    return max(latest), [Point(*row) for row in rows]


def budget_projections(session: Session, now: datetime) -> dict | None:
    calendar = load_event_calendar()
    data = final_points(session, now, calendar.season)
    if not data:
        return None
    cutoff, points = data
    return {
        "season": calendar.season,
        "through_round": cutoff,
        "season_ended": now.date() > calendar.events[-1].race_date
        or cutoff == calendar.events[-1].round_number,
        "items": project(points, cutoff),
    }

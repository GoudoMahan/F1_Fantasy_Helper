from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind, SnapshotPhase
from app.domain.enums import QualifyingStage, SessionStatus
from app.domain.scoring import (
    ConstructorWeekendInput,
    DriverWeekendInput,
    score_constructor,
    score_driver,
)
from app.persistence.models import (
    AssetRecord,
    AssetSnapshot,
    Event,
    ScoreBreakdownRecord,
    Season,
    SessionResult,
    SourceSnapshot,
)
from app.rules.models import RuleSet
from app.rules.provider import RuleProvider


@dataclass(frozen=True, kw_only=True)
class _ScoringContext:
    rules: RuleSet
    sessions: dict[int, dict[str, SessionResult]]
    team_driver_ids: dict[str, tuple[int, ...]]
    available_session_types: frozenset[str]


class ScoreBreakdownService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def rebuild(self, season: int, round_number: int) -> int:
        event, source = self._event_source(season, round_number)
        rows = self._asset_rows(source.id)
        context = self._context(event.id, rows, season)
        records = [record for row in rows for record in _records(event.id, row, context)]
        try:
            self._replace(event.id, context.rules.version, records)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return len(records)

    def _event_source(self, season: int, round_number: int) -> tuple[Event, SourceSnapshot]:
        row = self._session.execute(
            select(Event, SourceSnapshot)
            .join(Season, Event.season_id == Season.id)
            .join(SourceSnapshot, SourceSnapshot.event_id == Event.id)
            .where(
                Season.year == season,
                Event.round_number == round_number,
                SourceSnapshot.snapshot_phase == SnapshotPhase.FINAL,
            )
            .order_by(SourceSnapshot.fetched_at.desc())
            .limit(1)
        ).first()
        if row is None:
            raise ValueError("final Fantasy snapshot is required before scoring")
        return row

    def _asset_rows(self, source_id: int) -> list[tuple[AssetRecord, AssetSnapshot]]:
        statement = (
            select(AssetRecord, AssetSnapshot)
            .join(AssetSnapshot, AssetSnapshot.asset_id == AssetRecord.id)
            .where(AssetSnapshot.source_snapshot_id == source_id)
        )
        return list(self._session.execute(statement).all())

    def _context(
        self,
        event_id: int,
        rows: list[tuple[AssetRecord, AssetSnapshot]],
        season: int,
    ) -> _ScoringContext:
        sessions: dict[int, dict[str, SessionResult]] = defaultdict(dict)
        for result in self._session.scalars(
            select(SessionResult).where(SessionResult.event_id == event_id)
        ):
            sessions[result.asset_id][result.session_type] = result
        teams: dict[str, list[int]] = defaultdict(list)
        for asset, _ in rows:
            if asset.kind == AssetKind.DRIVER:
                teams[asset.team_name].append(asset.id)
        return _ScoringContext(
            rules=RuleProvider().get_rules(season),
            sessions=dict(sessions),
            team_driver_ids={name: tuple(ids) for name, ids in teams.items()},
            available_session_types=frozenset(
                session_type
                for driver_sessions in sessions.values()
                for session_type in driver_sessions
            ),
        )

    def _replace(
        self,
        event_id: int,
        rules_version: str,
        records: list[ScoreBreakdownRecord],
    ) -> None:
        existing = self._session.execute(
            select(
                ScoreBreakdownRecord.asset_id,
                ScoreBreakdownRecord.category,
                ScoreBreakdownRecord.points,
            ).where(
                ScoreBreakdownRecord.event_id == event_id,
                ScoreBreakdownRecord.rules_version == rules_version,
            )
        ).all()
        expected = [(record.asset_id, record.category, record.points) for record in records]
        if sorted(existing) == sorted(expected):
            return
        self._session.execute(
            delete(ScoreBreakdownRecord).where(
                ScoreBreakdownRecord.event_id == event_id,
                ScoreBreakdownRecord.rules_version == rules_version,
            )
        )
        self._session.add_all(records)


def _records(
    event_id: int,
    row: tuple[AssetRecord, AssetSnapshot],
    context: _ScoringContext,
) -> tuple[ScoreBreakdownRecord, ...]:
    asset, snapshot = row
    if snapshot.round_points is None:
        return ()
    categories = _categories(asset, context)
    known_total = sum(categories.values())
    categories["fantasy_round_total"] = snapshot.round_points
    categories["unresolved_official_components"] = snapshot.round_points - known_total
    return tuple(
        ScoreBreakdownRecord(
            event_id=event_id,
            asset_id=asset.id,
            category=category,
            points=points,
            rules_version=context.rules.version,
        )
        for category, points in categories.items()
    )


def _categories(asset: AssetRecord, context: _ScoringContext) -> dict[str, int]:
    if asset.kind == AssetKind.DRIVER:
        weekend = _weekend(asset.id, context)
        return dict(score_driver(weekend, context.rules).categories)
    driver_ids = context.team_driver_ids.get(asset.name, ())
    weekends = tuple(_weekend(asset_id, context) for asset_id in driver_ids)
    qualifying = _qualifying_stage(weekends)
    constructor = ConstructorWeekendInput(drivers=weekends, qualifying_stage=qualifying)
    return dict(score_constructor(constructor, context.rules).categories)


def _weekend(asset_id: int, context: _ScoringContext) -> DriverWeekendInput:
    sessions = context.sessions.get(asset_id, {})
    qualifying = sessions.get("qualifying")
    sprint = sessions.get("sprint")
    race = sessions.get("race")
    return DriverWeekendInput(
        qualifying_position=qualifying.finish_position if qualifying else None,
        qualifying_status=_status(qualifying, "qualifying", context),
        sprint_start=sprint.grid_position if sprint else None,
        sprint_finish=sprint.finish_position if sprint else None,
        sprint_status=_status(sprint, "sprint", context),
        race_start=race.grid_position if race else None,
        race_finish=race.finish_position if race else None,
        race_status=_status(race, "race", context),
    )


def _status(
    result: SessionResult | None,
    session_type: str,
    context: _ScoringContext,
) -> SessionStatus:
    if result is not None:
        return SessionStatus(result.status)
    if session_type not in context.available_session_types:
        return SessionStatus.CLASSIFIED
    if session_type == "qualifying":
        return SessionStatus.NO_TIME
    return SessionStatus.NOT_CLASSIFIED


def _qualifying_stage(weekends: tuple[DriverWeekendInput, ...]) -> QualifyingStage | None:
    positions = [item.qualifying_position for item in weekends if item.qualifying_position]
    if len(positions) != 2:
        return None
    q3_count = sum(position <= 10 for position in positions)
    q2_count = sum(position <= 15 for position in positions)
    if q3_count:
        return QualifyingStage.BOTH_Q3 if q3_count == 2 else QualifyingStage.ONE_Q3
    if q2_count:
        return QualifyingStage.BOTH_Q2 if q2_count == 2 else QualifyingStage.ONE_Q2
    return QualifyingStage.NEITHER_Q2

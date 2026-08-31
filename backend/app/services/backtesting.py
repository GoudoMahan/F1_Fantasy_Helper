import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, time
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.forecasting.backtest import (
    BacktestCase,
    BacktestResult,
    BacktestSnapshot,
    rolling_backtest,
)
from app.forecasting.models import ForecastInput, ForecastStrategy
from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.backtest_summary_repositories import (
    BacktestSummaryInput,
    BacktestSummaryKey,
    BacktestSummaryRepository,
)
from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.seed.import_2026 import CalendarEvent, load_event_calendar
from app.services.forecasting import MODEL_SEED, MODEL_VERSION


@dataclass(frozen=True, kw_only=True)
class BacktestReport:
    result: BacktestResult
    target_rounds: tuple[int, ...]
    latest_bias_direction: str
    generated_at: datetime
    through_round: int
    stale: bool
    input_fingerprint: str


@dataclass(frozen=True, kw_only=True)
class _HistoryPoint:
    asset_id: int
    name: str
    kind: AssetKind
    price_tenths: int
    round_number: int
    season_points: int
    round_points: int | None
    price_change_tenths: int
    source_id: int
    fetched_at: datetime


@dataclass(frozen=True, kw_only=True)
class _CaseContext:
    target_round: int
    lock_time: datetime
    points: tuple[_HistoryPoint, ...]
    actual: int


@dataclass(frozen=True, kw_only=True)
class _BacktestInputSignature:
    through_round: int
    fingerprint: str


class BacktestQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime] | None = None) -> None:
        self._session = session
        self._summaries = BacktestSummaryRepository(session)
        self._clock = clock or _utc_now

    def run(self, strategy: ForecastStrategy) -> BacktestReport | None:
        signature = self._input_signature()
        if signature is None:
            return None
        key = BacktestSummaryKey(
            model_version=MODEL_VERSION,
            strategy=strategy.value,
            through_round=signature.through_round,
            input_fingerprint=signature.fingerprint,
        )
        cached = self._summaries.find(key)
        if cached is not None:
            return _cached_report(cached)
        try:
            cases = self._cases()
            if not cases:
                return None
            result = rolling_backtest(cases, strategy, MODEL_SEED)
        except Exception:
            stale = self._summaries.find_latest(MODEL_VERSION, strategy.value)
            return _cached_report(stale, stale=True) if stale is not None else None
        rounds = tuple(sorted({case.target_round for case in cases}))
        report = BacktestReport(
            result=result,
            target_rounds=rounds,
            latest_bias_direction=_latest_bias(result, rounds[-1]),
            generated_at=self._clock(),
            through_round=signature.through_round,
            stale=False,
            input_fingerprint=signature.fingerprint,
        )
        self._summaries.upsert(_summary_input(report, strategy))
        return report

    def _cases(self) -> tuple[BacktestCase, ...]:
        cases: list[BacktestCase] = []
        for event in load_event_calendar().events:
            cases.extend(self._event_cases(event))
        return tuple(cases)

    def _input_signature(self) -> _BacktestInputSignature | None:
        through_round = self._session.scalar(
            select(func.max(Event.round_number))
            .join(AssetSnapshot, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(
                AssetSnapshot.round_points.is_not(None),
                SourceSnapshot.snapshot_phase == "final",
            )
        )
        if through_round is None:
            return None
        rows = self._session.execute(
            select(
                Event.round_number,
                AssetSnapshot.asset_id,
                AssetSnapshot.source_snapshot_id,
                AssetSnapshot.price_tenths,
                AssetSnapshot.season_points,
                AssetSnapshot.round_points,
                AssetSnapshot.round_change_tenths,
                SourceSnapshot.fetched_at,
                SourceSnapshot.content_hash,
            )
            .join(Event, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(SourceSnapshot.parse_status == "complete")
            .order_by(Event.round_number, AssetSnapshot.asset_id, SourceSnapshot.id)
        ).all()
        return _BacktestInputSignature(
            through_round=through_round,
            fingerprint=_rows_fingerprint(rows),
        )

    def _event_cases(self, event: CalendarEvent) -> tuple[BacktestCase, ...]:
        lock_time = datetime.combine(event.start_date, time.min, tzinfo=UTC)
        history = self._history_before(event.round_number, lock_time)
        actuals = self._actuals(event.round_number)
        return tuple(
            _case(
                _CaseContext(
                    target_round=event.round_number,
                    lock_time=lock_time,
                    points=points,
                    actual=actual,
                )
            )
            for asset_id, actual in actuals.items()
            if (points := history.get(asset_id))
        )

    def _history_before(
        self,
        target_round: int,
        lock_time: datetime,
    ) -> dict[int, tuple[_HistoryPoint, ...]]:
        rows = self._session.execute(
            _history_statement(target_round, lock_time)
        ).all()
        latest = {
            (row[0].id, row[2].round_number): _point(row)
            for row in rows
        }
        grouped: dict[int, list[_HistoryPoint]] = {}
        for point in latest.values():
            grouped.setdefault(point.asset_id, []).append(point)
        return {
            asset_id: tuple(sorted(points, key=lambda item: item.round_number))
            for asset_id, points in grouped.items()
        }

    def _actuals(self, target_round: int) -> dict[int, int]:
        rows = self._session.execute(
            select(AssetSnapshot, SourceSnapshot)
            .join(Event, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(
                Event.round_number == target_round,
                AssetSnapshot.round_points.is_not(None),
                SourceSnapshot.snapshot_phase == "final",
            )
            .order_by(SourceSnapshot.fetched_at)
        ).all()
        return {value.asset_id: value.round_points for value, _source in rows}


def _history_statement(target_round: int, lock_time: datetime):
    return (
        select(AssetRecord, AssetSnapshot, Event, SourceSnapshot)
        .join(AssetSnapshot, AssetSnapshot.asset_id == AssetRecord.id)
        .join(Event, AssetSnapshot.event_id == Event.id)
        .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
        .where(
            Event.round_number < target_round,
            SourceSnapshot.fetched_at < lock_time,
            SourceSnapshot.parse_status == "complete",
        )
        .order_by(AssetRecord.id, Event.round_number, SourceSnapshot.fetched_at)
    )


def _point(
    row: tuple[AssetRecord, AssetSnapshot, Event, SourceSnapshot],
) -> _HistoryPoint:
    asset, value, event, source = row
    return _HistoryPoint(
        asset_id=asset.id,
        name=asset.name,
        kind=AssetKind(asset.kind),
        price_tenths=value.price_tenths,
        round_number=event.round_number,
        season_points=value.season_points,
        round_points=value.round_points,
        price_change_tenths=value.round_change_tenths,
        source_id=source.id,
        fetched_at=_aware(source.fetched_at),
    )


def _case(context: _CaseContext) -> BacktestCase:
    latest = context.points[-1]
    return BacktestCase(
        target_round=context.target_round,
        target_lock_time=context.lock_time,
        asset=ForecastInput(
            asset_id=latest.asset_id,
            name=latest.name,
            kind=latest.kind,
            price_tenths=latest.price_tenths,
            round_scores=_scores(context.points),
            price_changes_tenths=tuple(
                item.price_change_tenths for item in context.points
            ),
        ),
        actual_points=context.actual,
        input_snapshots=tuple(
            BacktestSnapshot(
                snapshot_id=item.source_id,
                round_number=item.round_number,
                fetched_at=item.fetched_at,
            )
            for item in context.points
        ),
    )


def _scores(points: tuple[_HistoryPoint, ...]) -> tuple[int, ...]:
    scores: list[int] = []
    previous = 0
    for point in points:
        score = point.round_points
        scores.append(score if score is not None else point.season_points - previous)
        previous = point.season_points
    return tuple(scores)


def _latest_bias(result: BacktestResult, latest_round: int) -> str:
    errors = [item.error for item in result.predictions if item.target_round == latest_round]
    average = sum(errors) / len(errors)
    if average > 0.5:
        return "over"
    if average < -0.5:
        return "under"
    return "neutral"


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _rows_fingerprint(rows: list[tuple]) -> str:
    payload = [
        tuple(value.isoformat() if isinstance(value, datetime) else value for value in row)
        for row in rows
    ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode()).hexdigest()


def _summary_input(report: BacktestReport, strategy: ForecastStrategy) -> BacktestSummaryInput:
    return BacktestSummaryInput(
        model_version=MODEL_VERSION,
        strategy=strategy.value,
        through_round=report.through_round,
        input_fingerprint=report.input_fingerprint,
        generated_at=report.generated_at,
        observation_count=report.result.observation_count,
        mae=report.result.mae,
        bias=report.result.bias,
        interval_coverage=report.result.interval_coverage,
        target_rounds=report.target_rounds,
        latest_bias_direction=report.latest_bias_direction,
    )


def _cached_report(value: BacktestSummaryRecord, stale: bool = False) -> BacktestReport:
    return BacktestReport(
        result=BacktestResult(
            observation_count=value.observation_count,
            mae=float(value.mae),
            bias=float(value.bias),
            interval_coverage=float(value.interval_coverage),
            predictions=(),
        ),
        target_rounds=tuple(json.loads(value.target_rounds)),
        latest_bias_direction=value.latest_bias_direction,
        generated_at=_aware(value.generated_at),
        through_round=value.through_round,
        stale=stale,
        input_fingerprint=value.input_fingerprint,
    )


def _utc_now() -> datetime:
    return datetime.now(UTC)

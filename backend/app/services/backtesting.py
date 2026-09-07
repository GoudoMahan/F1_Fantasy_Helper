import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.forecasting.backtest import (
    BacktestCase,
    BacktestResult,
    BacktestRoundDetail,
    rolling_backtest,
    summarize_rounds,
)
from app.forecasting.models import ForecastStrategy
from app.persistence.backtest_models import BacktestSummaryRecord
from app.persistence.backtest_summary_repositories import (
    BacktestSummaryInput,
    BacktestSummaryKey,
    BacktestSummaryRepository,
    round_details_from_json,
)
from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.services.backtest_cases import BacktestCaseBuilder
from app.services.forecasting import MODEL_SEED, MODEL_VERSION


@dataclass(frozen=True, kw_only=True)
class BacktestReport:
    result: BacktestResult
    round_details: tuple[BacktestRoundDetail, ...]
    target_rounds: tuple[int, ...]
    latest_bias_direction: str
    generated_at: datetime
    through_round: int
    stale: bool
    input_fingerprint: str


@dataclass(frozen=True, kw_only=True)
class _BacktestInputSignature:
    through_round: int
    fingerprint: str


class BacktestQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime] | None = None) -> None:
        self._session = session
        self._summaries = BacktestSummaryRepository(session)
        self._clock = clock or (lambda: datetime.now(UTC))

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
        if cached is not None and _has_round_details(cached):
            return _cached_report(cached)
        try:
            cases = self._cases()
            if not cases:
                return None
            result = rolling_backtest(cases, strategy, MODEL_SEED)
        except Exception:
            stale = self._summaries.find_latest(MODEL_VERSION, strategy.value)
            if stale is None:
                raise
            return _cached_report(stale, stale=True)
        rounds = tuple(sorted({case.target_round for case in cases}))
        round_details = summarize_rounds(
            result.predictions,
            {case.asset.asset_id: case.asset.name for case in cases},
        )
        report = BacktestReport(
            result=result,
            round_details=round_details,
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
        return BacktestCaseBuilder(self._session).build()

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
                SourceSnapshot.snapshot_phase,
                AssetRecord.name,
                AssetRecord.kind,
            )
            .select_from(AssetSnapshot)
            .join(Event, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .join(AssetRecord, AssetSnapshot.asset_id == AssetRecord.id)
            .where(SourceSnapshot.parse_status == "complete")
            .order_by(Event.round_number, AssetSnapshot.asset_id, SourceSnapshot.id)
        ).all()
        configuration = (MODEL_VERSION, MODEL_SEED, load_event_calendar().model_dump_json())
        return _BacktestInputSignature(
            through_round=through_round,
            fingerprint=_rows_fingerprint([*rows, configuration]),
        )


def _latest_bias(result: BacktestResult, latest_round: int) -> str:
    errors = [item.error for item in result.predictions if item.target_round == latest_round]
    average = sum(errors) / len(errors)
    if average > 0.5:
        return "over"
    if average < -0.5:
        return "under"
    return "neutral"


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
        round_details=report.round_details,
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
        round_details=round_details_from_json(value.round_details_json),
        target_rounds=tuple(json.loads(value.target_rounds)),
        latest_bias_direction=value.latest_bias_direction,
        generated_at=value.generated_at.replace(tzinfo=value.generated_at.tzinfo or UTC),
        through_round=value.through_round,
        stale=stale,
        input_fingerprint=value.input_fingerprint,
    )


def _has_round_details(value: BacktestSummaryRecord) -> bool:
    try:
        return bool(round_details_from_json(value.round_details_json))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        return False

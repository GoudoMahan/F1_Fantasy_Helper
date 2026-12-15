import json
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.forecasting.backtest import BacktestMode
from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.services.forecasting import MODEL_SEED, MODEL_VERSION
from app.services.public_archive import ARCHIVE_PATH


@dataclass(frozen=True, kw_only=True)
class BacktestInputSignature:
    through_round: int
    fingerprint: str


class BacktestInputSignatureQuery:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, mode: BacktestMode = BacktestMode.STRICT) -> BacktestInputSignature | None:
        calendar = load_event_calendar()
        rows = self._signature_rows()
        locks = {event.round_number: event.lock_at for event in calendar.events}
        through_round = (
            _last_evaluable_round(rows, locks) if mode == BacktestMode.STRICT
            else max((row.round_number for row in rows if row.round_number in locks), default=None)
        )
        if through_round is None:
            return None
        configuration = ("prior-final-v1", MODEL_VERSION, MODEL_SEED, calendar.model_dump_json())
        if mode != BacktestMode.STRICT:
            configuration += (mode.value, "replay-v1")
        if mode == BacktestMode.ARCHIVE:
            configuration += (sha256(ARCHIVE_PATH.read_bytes()).hexdigest(),)
        return BacktestInputSignature(
            through_round=through_round,
            fingerprint=_rows_fingerprint([*rows, configuration]),
        )

    def _signature_rows(self) -> list[tuple]:
        return list(
            self._session.execute(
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
                .join(Season, Event.season_id == Season.id)
                .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
                .join(AssetRecord, AssetSnapshot.asset_id == AssetRecord.id)
                .where(
                    Season.year == 2026,
                    SourceSnapshot.parse_status == "complete",
                    SourceSnapshot.snapshot_phase == "final",
                    AssetSnapshot.round_points.is_not(None),
                )
                .order_by(Event.round_number, AssetSnapshot.asset_id, SourceSnapshot.id)
            ).all()
        )


def _last_evaluable_round(rows: list[tuple], locks: dict[int, datetime]) -> int | None:
    actuals = {(row.round_number, row.asset_id) for row in rows}
    eligible = []
    for row in rows:
        target = row.round_number + 1
        fetched = row.fetched_at.replace(tzinfo=row.fetched_at.tzinfo or UTC)
        if target in locks and fetched < locks[target] and (target, row.asset_id) in actuals:
            eligible.append(target)
    return max(eligible, default=None)


def _rows_fingerprint(rows: list[tuple]) -> str:
    payload = [
        tuple(value.isoformat() if isinstance(value, datetime) else value for value in row)
        for row in rows
    ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode()).hexdigest()

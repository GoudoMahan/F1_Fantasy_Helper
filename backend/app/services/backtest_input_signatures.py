import json
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.persistence.models import AssetRecord, AssetSnapshot, Event, SourceSnapshot
from app.seed.import_2026 import load_event_calendar
from app.services.forecasting import MODEL_SEED, MODEL_VERSION


@dataclass(frozen=True, kw_only=True)
class BacktestInputSignature:
    through_round: int
    fingerprint: str


class BacktestInputSignatureQuery:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> BacktestInputSignature | None:
        through_round = self._through_round()
        if through_round is None:
            return None
        rows = self._signature_rows()
        configuration = (MODEL_VERSION, MODEL_SEED, load_event_calendar().model_dump_json())
        return BacktestInputSignature(
            through_round=through_round,
            fingerprint=_rows_fingerprint([*rows, configuration]),
        )

    def _through_round(self) -> int | None:
        return self._session.scalar(
            select(func.max(Event.round_number))
            .join(AssetSnapshot, AssetSnapshot.event_id == Event.id)
            .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
            .where(
                AssetSnapshot.round_points.is_not(None),
                SourceSnapshot.snapshot_phase == "final",
            )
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
                .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
                .join(AssetRecord, AssetSnapshot.asset_id == AssetRecord.id)
                .where(SourceSnapshot.parse_status == "complete")
                .order_by(Event.round_number, AssetSnapshot.asset_id, SourceSnapshot.id)
            ).all()
        )


def _rows_fingerprint(rows: list[tuple]) -> str:
    payload = [
        tuple(value.isoformat() if isinstance(value, datetime) else value for value in row)
        for row in rows
    ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256(encoded.encode()).hexdigest()

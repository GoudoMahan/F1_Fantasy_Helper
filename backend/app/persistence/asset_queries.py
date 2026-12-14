from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, defer

from app.domain.assets import AssetKind, DataConfidence
from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot


@dataclass(frozen=True, kw_only=True)
class SourceRow:
    id: int
    url: str
    fetched_at: datetime
    confidence: DataConfidence
    round_number: int
    event_name: str


@dataclass(frozen=True, kw_only=True)
class AssetValueRow:
    asset_id: int
    name: str
    kind: AssetKind
    team_name: str
    round_number: int
    event_name: str
    price_tenths: int
    season_points: int
    selection_percent: Decimal | None
    round_change_tenths: int
    source: SourceRow


class AssetQueryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def latest_source(self, season: int) -> SourceRow | None:
        statement = (
            select(SourceSnapshot, Event)
            .options(defer(SourceSnapshot.raw_content))
            .select_from(SourceSnapshot)
            .join(Season, SourceSnapshot.season_id == Season.id)
            .join(Event, SourceSnapshot.event_id == Event.id)
            .where(Season.year == season, SourceSnapshot.parse_status == "complete")
            .order_by(Event.round_number.desc(), SourceSnapshot.fetched_at.desc())
            .limit(1)
        )
        row = self._session.execute(statement).first()
        return _to_source(*row) if row is not None else None

    def list_sources(self, season: int) -> list[SourceRow]:
        statement = (
            select(SourceSnapshot, Event)
            .options(defer(SourceSnapshot.raw_content))
            .select_from(SourceSnapshot)
            .join(Season, SourceSnapshot.season_id == Season.id)
            .join(Event, SourceSnapshot.event_id == Event.id)
            .where(Season.year == season, SourceSnapshot.parse_status == "complete")
            .order_by(Event.round_number, SourceSnapshot.fetched_at)
        )
        return [_to_source(*row) for row in self._session.execute(statement).all()]

    def list_latest(self, source_id: int, kind: AssetKind | None) -> list[AssetValueRow]:
        statement = _asset_statement().where(AssetSnapshot.source_snapshot_id == source_id)
        if kind is not None:
            statement = statement.where(AssetRecord.kind == kind)
        statement = statement.order_by(AssetSnapshot.season_points.desc(), AssetRecord.name)
        return [_to_asset_value(*row) for row in self._session.execute(statement).all()]

    def history(self, asset_id: int) -> list[AssetValueRow]:
        return self.history_for_assets((asset_id,))

    def history_for_assets(self, asset_ids: tuple[int, ...]) -> list[AssetValueRow]:
        if not asset_ids:
            return []
        statement = (
            _asset_statement()
            .where(
                AssetRecord.id.in_(asset_ids),
                SourceSnapshot.parse_status == "complete",
            )
            .order_by(AssetRecord.id, Event.round_number, SourceSnapshot.fetched_at)
        )
        return [_to_asset_value(*row) for row in self._session.execute(statement).all()]


def _asset_statement():
    return (
        select(AssetRecord, AssetSnapshot, Event, SourceSnapshot)
        .options(defer(SourceSnapshot.raw_content))
        .join(AssetSnapshot, AssetSnapshot.asset_id == AssetRecord.id)
        .join(Event, AssetSnapshot.event_id == Event.id)
        .join(SourceSnapshot, AssetSnapshot.source_snapshot_id == SourceSnapshot.id)
    )


def _to_source(source: SourceSnapshot, event: Event) -> SourceRow:
    return SourceRow(
        id=source.id,
        url=source.source_url,
        fetched_at=source.fetched_at,
        confidence=DataConfidence(source.confidence),
        round_number=event.round_number,
        event_name=event.name,
    )


def _to_asset_value(
    asset: AssetRecord,
    value: AssetSnapshot,
    event: Event,
    source: SourceSnapshot,
) -> AssetValueRow:
    return AssetValueRow(
        asset_id=asset.id,
        name=asset.name,
        kind=AssetKind(asset.kind),
        team_name=asset.team_name,
        round_number=event.round_number,
        event_name=event.name,
        price_tenths=value.price_tenths,
        season_points=value.season_points,
        selection_percent=value.selection_percent,
        round_change_tenths=value.round_change_tenths,
        source=_to_source(source, event),
    )

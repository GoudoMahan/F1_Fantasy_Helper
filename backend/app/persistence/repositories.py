from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import (
    Asset,
    AssetKind,
    NormalizedAssetSnapshot,
    NormalizedBatch,
    SnapshotSummary,
)
from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot


class IncompleteBatchError(ValueError):
    """Raised before persistence when a normalized batch is incomplete."""


class AssetRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_assets(self, season: int, kind: AssetKind | None = None) -> list[Asset]:
        statement = select(AssetRecord, Season.year).join(Season).where(Season.year == season)
        if kind is not None:
            statement = statement.where(AssetRecord.kind == kind)
        statement = statement.order_by(AssetRecord.name)
        rows = self._session.execute(statement).all()
        return [
            Asset(
                id=record.id,
                season=year,
                name=record.name,
                kind=AssetKind(record.kind),
                team_name=record.team_name,
            )
            for record, year in rows
        ]


class SnapshotRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_validated(self, batch: NormalizedBatch) -> SnapshotSummary:
        _validate_complete(batch)
        existing = self._session.scalar(
            select(SourceSnapshot).where(SourceSnapshot.content_hash == batch.content_hash)
        )
        if existing is not None:
            count = self._session.scalar(
                select(func.count(AssetSnapshot.id)).where(
                    AssetSnapshot.source_snapshot_id == existing.id
                )
            )
            return SnapshotSummary(snapshot_id=existing.id, record_count=count or 0, reused=True)
        try:
            summary = self._store_batch(batch)
            self._session.commit()
            return summary
        except Exception:
            self._session.rollback()
            raise

    def _store_batch(self, batch: NormalizedBatch) -> SnapshotSummary:
        season = _get_or_create_season(self._session, batch.season)
        event = _get_or_create_event(self._session, season, batch)
        source = SourceSnapshot(
            season_id=season.id,
            event_id=event.id,
            source_url=batch.source_url,
            fetched_at=batch.fetched_at,
            timestamp_precision=batch.timestamp_precision,
            content_hash=batch.content_hash,
            raw_content=batch.raw_content,
            parse_status="complete",
            confidence=batch.confidence.value,
        )
        self._session.add(source)
        self._session.flush()
        for normalized in batch.assets:
            asset = _get_or_create_asset(self._session, season, normalized)
            self._session.add(
                AssetSnapshot(
                    source_snapshot_id=source.id,
                    asset_id=asset.id,
                    event_id=event.id,
                    price_tenths=normalized.price_tenths,
                    season_points=normalized.season_points,
                    selection_percent=normalized.selection_percent,
                    round_change_tenths=normalized.round_change_tenths,
                )
            )
        self._session.flush()
        return SnapshotSummary(snapshot_id=source.id, record_count=len(batch.assets), reused=False)


def _validate_complete(batch: NormalizedBatch) -> None:
    counts = Counter(asset.kind for asset in batch.assets)
    actual = (counts[AssetKind.DRIVER], counts[AssetKind.CONSTRUCTOR])
    expected = (batch.expected_driver_count, batch.expected_constructor_count)
    names = [(asset.kind, asset.name.casefold()) for asset in batch.assets]
    if actual != expected:
        raise IncompleteBatchError(
            f"Expected {expected[0]} drivers and {expected[1]} constructors; got {actual}"
        )
    if len(names) != len(set(names)):
        raise IncompleteBatchError("Asset names must be unique within each kind")
    invalid_price = next(
        (
            asset
            for asset in batch.assets
            if not batch.minimum_price_tenths <= asset.price_tenths <= batch.maximum_price_tenths
        ),
        None,
    )
    if invalid_price is not None:
        raise IncompleteBatchError(
            f"{invalid_price.name} price_tenths is outside the configured range"
        )


def _get_or_create_season(session: Session, year: int) -> Season:
    season = session.scalar(select(Season).where(Season.year == year))
    if season is None:
        season = Season(year=year)
        session.add(season)
        session.flush()
    return season


def _get_or_create_event(session: Session, season: Season, batch: NormalizedBatch) -> Event:
    event = session.scalar(
        select(Event).where(
            Event.season_id == season.id,
            Event.round_number == batch.round_number,
        )
    )
    if event is None:
        event = Event(season_id=season.id, round_number=batch.round_number, name=batch.event_name)
        session.add(event)
        session.flush()
    return event


def _get_or_create_asset(
    session: Session,
    season: Season,
    normalized: NormalizedAssetSnapshot,
) -> AssetRecord:
    asset = session.scalar(
        select(AssetRecord).where(
            AssetRecord.season_id == season.id,
            AssetRecord.kind == normalized.kind,
            AssetRecord.name == normalized.name,
        )
    )
    if asset is None:
        asset = AssetRecord(
            season_id=season.id,
            kind=normalized.kind,
            name=normalized.name,
            team_name=normalized.team_name,
        )
        session.add(asset)
        session.flush()
    return asset

from collections import Counter
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.assets import (
    AssetKind,
    NormalizedAssetSnapshot,
    NormalizedBatch,
    SnapshotSummary,
)
from app.persistence.models import AssetRecord, AssetSnapshot, Event, Season, SourceSnapshot


class IncompleteBatchError(ValueError):
    """Raised before persistence when a normalized batch is incomplete."""


@dataclass(frozen=True, kw_only=True)
class _SnapshotTarget:
    source_id: int
    event_id: int
    season: Season


class SnapshotRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_validated(self, batch: NormalizedBatch) -> SnapshotSummary:
        _validate_complete(batch)
        existing = self._find_source(batch)
        if existing is not None and existing.parse_status == "complete":
            return self._reused(existing)
        try:
            summary = self._promote(existing, batch) if existing else self._store_batch(batch)
            self._session.commit()
            return summary
        except Exception:
            self._session.rollback()
            raise

    def _find_source(self, batch: NormalizedBatch) -> SourceSnapshot | None:
        return self._session.scalar(
            select(SourceSnapshot)
            .join(Event)
            .join(Season)
            .where(
                Season.year == batch.season,
                Event.round_number == batch.round_number,
                SourceSnapshot.snapshot_phase == batch.snapshot_phase,
                SourceSnapshot.content_hash == batch.content_hash,
            )
        )

    def _reused(self, source: SourceSnapshot) -> SnapshotSummary:
        count = self._session.scalar(
            select(func.count(AssetSnapshot.id)).where(
                AssetSnapshot.source_snapshot_id == source.id
            )
        )
        return SnapshotSummary(snapshot_id=source.id, record_count=count or 0, reused=True)

    def _store_batch(self, batch: NormalizedBatch) -> SnapshotSummary:
        season = _get_or_create_season(self._session, batch.season)
        event = _get_or_create_event(self._session, season, batch)
        source = _new_source(season.id, event.id, batch)
        self._session.add(source)
        self._session.flush()
        self._store_assets(_target(source, event, season), batch)
        return _summary(source.id, batch)

    def _promote(
        self, source: SourceSnapshot, batch: NormalizedBatch
    ) -> SnapshotSummary:
        event = self._session.get(Event, source.event_id)
        season = self._session.get(Season, source.season_id)
        if event is None or season is None:
            raise ValueError("rejected source references missing event or season")
        source.parse_status = "complete"
        source.confidence = batch.confidence.value
        self._store_assets(_target(source, event, season), batch)
        return _summary(source.id, batch)

    def _store_assets(self, target: _SnapshotTarget, batch: NormalizedBatch) -> None:
        for normalized in batch.assets:
            asset = _get_or_create_asset(self._session, target.season, normalized)
            self._session.add(_asset_snapshot(target, asset.id, normalized))
        self._session.flush()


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
    invalid = next(
        (
            asset
            for asset in batch.assets
            if not batch.minimum_price_tenths <= asset.price_tenths <= batch.maximum_price_tenths
        ),
        None,
    )
    if invalid is not None:
        raise IncompleteBatchError(f"{invalid.name} price_tenths is outside the configured range")


def _new_source(season_id: int, event_id: int, batch: NormalizedBatch) -> SourceSnapshot:
    return SourceSnapshot(
        season_id=season_id,
        event_id=event_id,
        source_url=batch.source_url,
        fetched_at=batch.fetched_at,
        timestamp_precision=batch.timestamp_precision,
        content_hash=batch.content_hash,
        raw_content=batch.raw_content,
        parse_status="complete",
        confidence=batch.confidence.value,
        snapshot_phase=batch.snapshot_phase.value,
    )


def _target(source: SourceSnapshot, event: Event, season: Season) -> _SnapshotTarget:
    return _SnapshotTarget(source_id=source.id, event_id=event.id, season=season)


def _summary(source_id: int, batch: NormalizedBatch) -> SnapshotSummary:
    return SnapshotSummary(snapshot_id=source_id, record_count=len(batch.assets), reused=False)


def _asset_snapshot(
    target: _SnapshotTarget,
    asset_id: int,
    normalized: NormalizedAssetSnapshot,
) -> AssetSnapshot:
    return AssetSnapshot(
        source_snapshot_id=target.source_id,
        asset_id=asset_id,
        event_id=target.event_id,
        price_tenths=normalized.price_tenths,
        season_points=normalized.season_points,
        selection_percent=normalized.selection_percent,
        round_change_tenths=normalized.round_change_tenths,
        round_points=normalized.round_points,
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

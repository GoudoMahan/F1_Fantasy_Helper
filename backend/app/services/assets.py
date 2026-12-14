from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.analytics.metrics import AssetMetrics, AssetSnapshotValue, compute_asset_metrics
from app.domain.assets import AssetKind, DataConfidence
from app.persistence.asset_queries import AssetQueryRepository, AssetValueRow, SourceRow

STALE_AFTER = timedelta(hours=72)
PARSER_VERSION = "fantasy-json-v1"


@dataclass(frozen=True, kw_only=True)
class SourceStatus:
    url: str
    fetched_at: datetime
    confidence: DataConfidence
    parser_version: str
    is_stale: bool


@dataclass(frozen=True, kw_only=True)
class AssetHistoryPoint:
    round_number: int
    event_name: str
    price_tenths: int
    season_points: int
    selection_percent: Decimal | None
    round_change_tenths: int


@dataclass(frozen=True, kw_only=True)
class AssetView:
    id: int
    name: str
    kind: AssetKind
    team_name: str
    price_tenths: int
    season_points: int
    selection_percent: Decimal | None
    round_change_tenths: int
    metrics: AssetMetrics


@dataclass(frozen=True, kw_only=True)
class AssetCollection:
    items: tuple[AssetView, ...]
    source: SourceStatus | None


@dataclass(frozen=True, kw_only=True)
class AssetDetail:
    asset: AssetView
    history: tuple[AssetHistoryPoint, ...]
    source: SourceStatus


class AssetQueryService:
    def __init__(self, session: Session, clock: Callable[[], datetime]) -> None:
        self._repository = AssetQueryRepository(session)
        self._clock = clock

    def list_latest(self, season: int, kind: AssetKind | None) -> AssetCollection:
        source = self._repository.latest_source(season)
        if source is None:
            return AssetCollection(items=(), source=None)
        latest_rows = self._repository.list_latest(source.id, kind)
        items = tuple(self._to_view(row) for row in latest_rows)
        return AssetCollection(items=items, source=self._source_status(source))

    def detail(self, asset_id: int) -> AssetDetail | None:
        history = _latest_per_round(self._repository.history(asset_id))
        if not history:
            return None
        latest = history[-1]
        return AssetDetail(
            asset=self._to_view(latest, history),
            history=tuple(_history_point(row) for row in history),
            source=self._source_status(latest.source),
        )

    def _to_view(
        self,
        row: AssetValueRow,
        history: list[AssetValueRow] | None = None,
    ) -> AssetView:
        values = history or _latest_per_round(self._repository.history(row.asset_id))
        return AssetView(
            id=row.asset_id,
            name=row.name,
            kind=row.kind,
            team_name=row.team_name,
            price_tenths=row.price_tenths,
            season_points=row.season_points,
            selection_percent=row.selection_percent,
            round_change_tenths=row.round_change_tenths,
            metrics=compute_asset_metrics(_metric_values(values)),
        )

    def _source_status(self, source: SourceRow) -> SourceStatus:
        return build_source_status(source, self._clock)


def _metric_values(rows: list[AssetValueRow]) -> list[AssetSnapshotValue]:
    return [
        AssetSnapshotValue(
            round_number=row.round_number,
            price_tenths=row.price_tenths,
            season_points=row.season_points,
        )
        for row in rows
    ]


def _latest_per_round(rows: list[AssetValueRow]) -> list[AssetValueRow]:
    latest = {row.round_number: row for row in rows}
    return [latest[round_number] for round_number in sorted(latest)]


def _history_point(row: AssetValueRow) -> AssetHistoryPoint:
    return AssetHistoryPoint(
        round_number=row.round_number,
        event_name=row.event_name,
        price_tenths=row.price_tenths,
        season_points=row.season_points,
        selection_percent=row.selection_percent,
        round_change_tenths=row.round_change_tenths,
    )


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def build_source_status(
    source: SourceRow,
    clock: Callable[[], datetime],
) -> SourceStatus:
    fetched_at = _as_utc(source.fetched_at)
    return SourceStatus(
        url=source.url,
        fetched_at=fetched_at,
        confidence=source.confidence,
        parser_version=PARSER_VERSION,
        is_stale=clock() - fetched_at > STALE_AFTER,
    )

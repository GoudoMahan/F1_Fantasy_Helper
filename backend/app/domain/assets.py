from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from hashlib import sha256


class AssetKind(StrEnum):
    DRIVER = "driver"
    CONSTRUCTOR = "constructor"


class DataConfidence(StrEnum):
    VERIFIED_PUBLIC = "verified_public"
    MANUAL = "manual"
    ESTIMATED = "estimated"


class SnapshotPhase(StrEnum):
    UNKNOWN = "unknown"
    PRE_EVENT = "pre_event"
    PROVISIONAL = "provisional"
    FINAL = "final"


@dataclass(frozen=True, kw_only=True)
class NormalizedAssetSnapshot:
    name: str
    kind: AssetKind
    team_name: str
    price_tenths: int
    season_points: int
    selection_percent: Decimal | None
    round_change_tenths: int
    round_points: int | None = None


@dataclass(frozen=True, kw_only=True)
class NormalizedBatch:
    season: int
    round_number: int
    event_name: str
    source_url: str
    fetched_at: datetime
    timestamp_precision: str
    confidence: DataConfidence
    raw_content: str
    assets: tuple[NormalizedAssetSnapshot, ...]
    snapshot_phase: SnapshotPhase = SnapshotPhase.UNKNOWN
    expected_driver_count: int = 22
    expected_constructor_count: int = 11
    minimum_price_tenths: int = 30
    maximum_price_tenths: int = 340

    @property
    def content_hash(self) -> str:
        return sha256(self.raw_content.encode("utf-8")).hexdigest()


@dataclass(frozen=True, kw_only=True)
class Asset:
    id: int
    season: int
    name: str
    kind: AssetKind
    team_name: str


@dataclass(frozen=True, kw_only=True)
class SnapshotSummary:
    snapshot_id: int
    record_count: int
    reused: bool


@dataclass(frozen=True, kw_only=True)
class RejectedSourceSnapshot:
    season: int
    round_number: int
    event_name: str
    source_url: str
    fetched_at: datetime
    timestamp_precision: str
    confidence: DataConfidence
    raw_content: str
    snapshot_phase: SnapshotPhase = SnapshotPhase.UNKNOWN

    @property
    def content_hash(self) -> str:
        return sha256(self.raw_content.encode("utf-8")).hexdigest()

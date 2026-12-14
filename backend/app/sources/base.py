from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Protocol

from app.domain.assets import AssetKind, DataConfidence, NormalizedBatch, SnapshotPhase


@dataclass(frozen=True, kw_only=True)
class SourceContext:
    season: int
    round_number: int
    event_name: str
    snapshot_phase: SnapshotPhase = SnapshotPhase.UNKNOWN


@dataclass(frozen=True, kw_only=True)
class RawSnapshotMetadata:
    source_url: str
    fetched_at: datetime
    context: SourceContext


@dataclass(frozen=True, kw_only=True)
class RawSnapshot:
    text: str
    metadata: RawSnapshotMetadata

    @classmethod
    def from_text(cls, text: str, metadata: RawSnapshotMetadata) -> "RawSnapshot":
        return cls(text=text, metadata=metadata)

    @property
    def content_hash(self) -> str:
        return sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, kw_only=True)
class ValidationReport:
    is_complete: bool
    errors: tuple[str, ...]
    driver_count: int
    constructor_count: int


class SourceAdapter(Protocol):
    confidence: DataConfidence

    def fetch(self, context: SourceContext) -> RawSnapshot: ...

    def parse(self, raw: RawSnapshot) -> NormalizedBatch: ...

    def validate(self, batch: NormalizedBatch) -> ValidationReport: ...


def validate_asset_batch(batch: NormalizedBatch) -> ValidationReport:
    driver_count = sum(asset.kind is AssetKind.DRIVER for asset in batch.assets)
    constructor_count = sum(asset.kind is AssetKind.CONSTRUCTOR for asset in batch.assets)
    errors = _validation_errors(batch, driver_count, constructor_count)
    return ValidationReport(
        is_complete=not errors,
        errors=errors,
        driver_count=driver_count,
        constructor_count=constructor_count,
    )


def _validation_errors(
    batch: NormalizedBatch,
    driver_count: int,
    constructor_count: int,
) -> tuple[str, ...]:
    errors: list[str] = []
    expected = (batch.expected_driver_count, batch.expected_constructor_count)
    if (driver_count, constructor_count) != expected:
        errors.append("unexpected asset counts")
    names = [asset.name.casefold() for asset in batch.assets]
    if len(names) != len(set(names)):
        errors.append("duplicate asset names")
    if any(not asset.team_name.strip() for asset in batch.assets):
        errors.append("missing team name")
    if any(
        asset.selection_percent is not None and not 0 <= asset.selection_percent <= 100
        for asset in batch.assets
    ):
        errors.append("selection percentage outside 0-100")
    if any(
        not batch.minimum_price_tenths <= asset.price_tenths <= batch.maximum_price_tenths
        for asset in batch.assets
    ):
        errors.append("asset price outside configured range")
    return tuple(errors)

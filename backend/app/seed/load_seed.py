from datetime import datetime
from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy.orm import Session

from app.domain.assets import (
    AssetKind,
    DataConfidence,
    NormalizedAssetSnapshot,
    NormalizedBatch,
    SnapshotPhase,
    SnapshotSummary,
)
from app.persistence.repositories import SnapshotRepository


class SeedAsset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1, max_length=120)
    kind: AssetKind
    team_name: str = Field(min_length=1, max_length=120)
    price_tenths: int = Field(ge=0)
    season_points: int
    selection_percent: Decimal = Field(ge=0, le=100)
    round_change_tenths: int
    round_points: int | None = None


class SeedFile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    season: int = Field(ge=2023)
    round_number: int = Field(gt=0)
    event_name: str = Field(min_length=1, max_length=120)
    source_url: HttpUrl
    fetched_at: datetime
    timestamp_precision: str
    confidence: DataConfidence
    snapshot_phase: SnapshotPhase = SnapshotPhase.PRE_EVENT
    expected_driver_count: int = Field(gt=0)
    expected_constructor_count: int = Field(gt=0)
    minimum_price_tenths: int = Field(gt=0)
    maximum_price_tenths: int = Field(gt=0)
    assets: tuple[SeedAsset, ...]


def parse_seed(path: Path) -> NormalizedBatch:
    raw_content = path.read_text(encoding="utf-8")
    return parse_seed_text(raw_content)


def parse_seed_text(raw_content: str) -> NormalizedBatch:
    seed = SeedFile.model_validate_json(raw_content, strict=True)
    assets = tuple(NormalizedAssetSnapshot(**asset.model_dump()) for asset in seed.assets)
    return NormalizedBatch(
        season=seed.season,
        round_number=seed.round_number,
        event_name=seed.event_name,
        source_url=str(seed.source_url),
        fetched_at=seed.fetched_at,
        timestamp_precision=seed.timestamp_precision,
        confidence=seed.confidence,
        raw_content=raw_content,
        assets=assets,
        snapshot_phase=seed.snapshot_phase,
        expected_driver_count=seed.expected_driver_count,
        expected_constructor_count=seed.expected_constructor_count,
        minimum_price_tenths=seed.minimum_price_tenths,
        maximum_price_tenths=seed.maximum_price_tenths,
    )


def load_seed(session: Session, path: Path) -> SnapshotSummary:
    return SnapshotRepository(session).save_validated(parse_seed(path))

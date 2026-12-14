import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.domain.assets import (
    AssetKind,
    DataConfidence,
    NormalizedAssetSnapshot,
    NormalizedBatch,
)
from app.sources.base import (
    RawSnapshot,
    RawSnapshotMetadata,
    SourceContext,
    ValidationReport,
    validate_asset_batch,
)

FEED_URL = "https://fantasy.formula1.com/feeds/drivers/{round_number}_en.json"


class _FeedAsset(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    Skill: int
    Value: float
    OldPlayerValue: float
    FUllName: str = Field(min_length=1)
    TeamName: str
    OverallPpints: str
    GamedayPoints: str
    SelectedPercentage: str
    IsActive: str


class _FeedData(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    Value: list[_FeedAsset]


class _Feed(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    Data: _FeedData


class FantasyPublicAdapter:
    confidence = DataConfidence.VERIFIED_PUBLIC

    def fetch(self, context: SourceContext) -> RawSnapshot:
        if context.round_number < 1:
            raise ValueError("round_number must be positive")
        source_url = FEED_URL.format(round_number=context.round_number)
        response = httpx.get(source_url, timeout=15.0, follow_redirects=False)
        response.raise_for_status()
        metadata = RawSnapshotMetadata(
            source_url=source_url,
            fetched_at=datetime.now(UTC),
            context=context,
        )
        return RawSnapshot.from_text(response.text, metadata)

    def parse(self, raw: RawSnapshot) -> NormalizedBatch:
        feed = _Feed.model_validate(json.loads(raw.text), strict=True)
        assets = tuple(_normalize_asset(item) for item in feed.Data.Value if item.IsActive == "1")
        context = raw.metadata.context
        return NormalizedBatch(
            season=context.season,
            round_number=context.round_number,
            event_name=context.event_name,
            source_url=raw.metadata.source_url,
            fetched_at=raw.metadata.fetched_at,
            timestamp_precision="instant",
            confidence=DataConfidence.VERIFIED_PUBLIC,
            raw_content=raw.text,
            assets=assets,
            snapshot_phase=context.snapshot_phase,
        )

    def validate(self, batch: NormalizedBatch) -> ValidationReport:
        return validate_asset_batch(batch)


def _normalize_asset(item: _FeedAsset) -> NormalizedAssetSnapshot:
    kind = _asset_kind(item.Skill)
    name = item.FUllName.strip()
    return NormalizedAssetSnapshot(
        name=name,
        kind=kind,
        team_name=(item.TeamName.strip() if kind is AssetKind.DRIVER else name),
        price_tenths=_tenths(item.Value),
        season_points=int(Decimal(item.OverallPpints)),
        selection_percent=(
            Decimal(item.SelectedPercentage) if item.SelectedPercentage.strip() else None
        ),
        round_change_tenths=_tenths(item.Value) - _tenths(item.OldPlayerValue),
        round_points=int(Decimal(item.GamedayPoints)),
    )


def _asset_kind(skill: int) -> AssetKind:
    if skill == 1:
        return AssetKind.DRIVER
    if skill == 2:
        return AssetKind.CONSTRUCTOR
    raise ValueError(f"unsupported Skill value: {skill}")


def _tenths(value: float) -> int:
    decimal_value = Decimal(str(value)) * 10
    if decimal_value != decimal_value.to_integral_value():
        raise ValueError("asset price must use one decimal place")
    return int(decimal_value)

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.domain.assets import AssetKind
from app.persistence.repositories import AssetRepository, SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.assets import AssetQueryService

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_history_uses_only_latest_complete_snapshot_per_round(session: Session) -> None:
    # Arrange
    original = parse_seed(SEED_PATH)
    updated_asset = replace(original.assets[0], price_tenths=257)
    updated = replace(
        original,
        fetched_at=original.fetched_at + timedelta(hours=1),
        raw_content=original.raw_content + "\nupdated-same-round",
        assets=(updated_asset, *original.assets[1:]),
    )
    repository = SnapshotRepository(session)
    repository.save_validated(original)
    repository.save_validated(updated)
    kimi = next(
        asset
        for asset in AssetRepository(session).list_assets(2026, AssetKind.DRIVER)
        if asset.name == "Kimi Antonelli"
    )

    # Act
    detail = AssetQueryService(session, lambda: datetime(2026, 7, 20, tzinfo=UTC)).detail(kimi.id)

    # Assert
    assert detail is not None
    assert len(detail.history) == 1
    assert detail.history[0].price_tenths == 257

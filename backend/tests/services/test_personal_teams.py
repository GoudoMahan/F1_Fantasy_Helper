from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.domain.personal_teams import CreatePersonalTeam
from app.persistence.asset_queries import AssetQueryRepository
from app.persistence.repositories import SnapshotRepository
from app.seed.load_seed import parse_seed
from app.services.personal_teams import PersonalTeamService, PersonalTeamValidationError

SEED_PATH = Path(__file__).parents[2] / "app" / "seed" / "2026_round_11.json"


def test_valid_personal_team_round_trips_with_stable_asset_ids(session: Session) -> None:
    # Arrange
    asset_ids = _legal_asset_ids(session)
    service = PersonalTeamService(session)

    # Act
    created = service.create(
        CreatePersonalTeam(name="主力阵容", asset_ids=asset_ids, budget_tenths=1000)
    )
    loaded = service.list_all()

    # Assert
    assert created.asset_ids == asset_ids
    assert loaded == (created,)
    assert created.total_cost_tenths <= created.budget_tenths


def test_personal_team_round_trips_transfer_boost_and_chip_state(session: Session) -> None:
    # Arrange
    asset_ids = _legal_asset_ids(session)
    request = CreatePersonalTeam(
        name="策略阵容",
        asset_ids=asset_ids,
        free_transfers=3,
        boosted_driver_id=asset_ids[0],
        active_chip="limitless",
        used_chips=("wildcard",),
    )

    # Act
    created = PersonalTeamService(session).create(request)

    # Assert
    assert created.free_transfers == 3
    assert created.boosted_driver_id == asset_ids[0]
    assert created.active_chip == "limitless"
    assert created.used_chips == ("wildcard",)


def test_rejects_active_chip_that_was_already_used(session: Session) -> None:
    # Arrange
    asset_ids = _legal_asset_ids(session)
    request = CreatePersonalTeam(
        name="非法 Chip",
        asset_ids=asset_ids,
        active_chip="wildcard",
        used_chips=("wildcard",),
    )

    # Act and Assert
    with pytest.raises(PersonalTeamValidationError, match="already been used"):
        PersonalTeamService(session).create(request)


def test_rejects_duplicate_or_wrong_asset_counts(session: Session) -> None:
    # Arrange
    asset_ids = _legal_asset_ids(session)
    invalid = (*asset_ids[:4], asset_ids[0], *asset_ids[5:])

    # Act and Assert
    with pytest.raises(PersonalTeamValidationError, match="unique"):
        PersonalTeamService(session).create(
            CreatePersonalTeam(name="非法阵容", asset_ids=invalid, budget_tenths=1000)
        )


def test_allows_at_most_three_personal_teams(session: Session) -> None:
    # Arrange
    asset_ids = _legal_asset_ids(session)
    service = PersonalTeamService(session)
    for index in range(3):
        service.create(
            CreatePersonalTeam(name=f"阵容 {index + 1}", asset_ids=asset_ids, budget_tenths=1000)
        )

    # Act and Assert
    with pytest.raises(PersonalTeamValidationError, match="three"):
        service.create(
            CreatePersonalTeam(name="第四阵容", asset_ids=asset_ids, budget_tenths=1000)
        )


def _legal_asset_ids(session: Session) -> tuple[int, ...]:
    SnapshotRepository(session).save_validated(parse_seed(SEED_PATH))
    repository = AssetQueryRepository(session)
    source = repository.latest_source(2026)
    assert source is not None
    assets = repository.list_latest(source.id, None)
    drivers = sorted(
        (asset for asset in assets if asset.kind == "driver"),
        key=lambda item: item.price_tenths,
    )
    constructors = sorted(
        (asset for asset in assets if asset.kind == "constructor"),
        key=lambda item: item.price_tenths,
    )
    return tuple(asset.asset_id for asset in (*drivers[:5], *constructors[:2]))

from dataclasses import dataclass
from datetime import UTC, datetime

from app.domain.personal_teams import CreatePersonalTeam, PersonalTeam
from app.persistence.asset_queries import AssetValueRow
from app.persistence.personal_team_models import PersonalTeamRecord


@dataclass(frozen=True, kw_only=True)
class TeamState:
    record: PersonalTeamRecord
    asset_ids: tuple[int, ...]
    used_chips: tuple[str, ...]


def team_record(request: CreatePersonalTeam) -> PersonalTeamRecord:
    return PersonalTeamRecord(
        name=request.name.strip(),
        budget_tenths=request.budget_tenths,
        free_transfers=request.free_transfers,
        boosted_driver_id=request.boosted_driver_id,
        active_chip=request.active_chip,
        created_at=datetime.now(UTC),
    )


def apply_request(record: PersonalTeamRecord, request: CreatePersonalTeam) -> None:
    record.name = request.name.strip()
    record.budget_tenths = request.budget_tenths
    record.free_transfers = request.free_transfers
    record.boosted_driver_id = request.boosted_driver_id
    record.active_chip = request.active_chip


def to_team(state: TeamState, current: tuple[AssetValueRow, ...]) -> PersonalTeam:
    prices = {asset.asset_id: asset.price_tenths for asset in current}
    return PersonalTeam(
        id=state.record.id,
        name=state.record.name,
        asset_ids=state.asset_ids,
        budget_tenths=state.record.budget_tenths,
        total_cost_tenths=sum(prices.get(item, 0) for item in state.asset_ids),
        free_transfers=state.record.free_transfers,
        boosted_driver_id=state.record.boosted_driver_id,
        active_chip=state.record.active_chip,
        used_chips=state.used_chips,
    )

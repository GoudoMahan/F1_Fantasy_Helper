from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class CreatePersonalTeam:
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int = 1000
    active_chip: str | None = None


@dataclass(frozen=True, kw_only=True)
class PersonalTeam:
    id: int
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int
    total_cost_tenths: int
    active_chip: str | None

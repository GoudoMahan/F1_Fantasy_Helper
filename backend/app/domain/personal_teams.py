from dataclasses import dataclass

FANTASY_CHIPS = (
    "autopilot",
    "x3_boost",
    "no_negative",
    "wildcard",
    "limitless",
    "final_fix",
)


@dataclass(frozen=True, kw_only=True)
class CreatePersonalTeam:
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int = 1000
    free_transfers: int = 2
    boosted_driver_id: int | None = None
    active_chip: str | None = None
    used_chips: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class PersonalTeam:
    id: int
    name: str
    asset_ids: tuple[int, ...]
    budget_tenths: int
    total_cost_tenths: int
    free_transfers: int
    boosted_driver_id: int | None
    active_chip: str | None
    used_chips: tuple[str, ...]

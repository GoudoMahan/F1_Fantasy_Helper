from datetime import date

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SourceMetadata(FrozenModel):
    url: HttpUrl
    retrieved_on: date


class TeamRules(FrozenModel):
    driver_count: int = Field(gt=0)
    constructor_count: int = Field(gt=0)
    budget_tenths: int = Field(gt=0)


class TransferRules(FrozenModel):
    free_per_round: int = Field(ge=0)
    maximum_carryover: int = Field(ge=0)
    extra_transfer_penalty: int = Field(le=0)


class PricingRules(FrozenModel):
    minimum_tenths: int = Field(gt=0)
    maximum_tenths: int = Field(gt=0)
    rolling_rounds: int = Field(gt=0)


class QualifyingRules(FrozenModel):
    result_points: dict[int, int]
    unclassified_points: int = Field(le=0)


class SprintRules(FrozenModel):
    result_points: dict[int, int]
    position_gain_points: int = Field(ge=0)
    position_loss_points: int = Field(le=0)
    maximum_position_loss: int = Field(le=0)
    overtake_points: int = Field(ge=0)
    fastest_lap_points: int = Field(ge=0)
    unclassified_points: int = Field(le=0)


class RaceRules(FrozenModel):
    result_points: dict[int, int]
    position_gain_points: int = Field(ge=0)
    position_loss_points: int = Field(le=0)
    overtake_points: int = Field(ge=0)
    fastest_lap_points: int = Field(ge=0)
    driver_of_the_day_points: int = Field(ge=0)
    unclassified_points: int = Field(le=0)


class PitStopRules(FrozenModel):
    under_2000_ms: int
    up_to_2199_ms: int
    up_to_2499_ms: int
    up_to_2999_ms: int
    over_3000_ms: int
    fastest_bonus: int
    world_record_bonus: int
    current_world_record_ms: int


class ConstructorRules(FrozenModel):
    qualifying_stage_points: dict[str, int]
    qualifying_dsq_points: int = Field(le=0)
    sprint_dsq_points: int = Field(le=0)
    race_dsq_points: int = Field(le=0)
    pit_stops: PitStopRules


class RuleSet(FrozenModel):
    season: int = Field(ge=2023)
    version: str = Field(min_length=1)
    source: SourceMetadata
    team: TeamRules
    transfers: TransferRules
    pricing: PricingRules
    qualifying: QualifyingRules
    sprint: SprintRules
    race: RaceRules
    constructor: ConstructorRules
    chips: tuple[str, ...]


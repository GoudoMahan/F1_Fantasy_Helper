from datetime import date

from pydantic import HttpUrl

from app.api.schemas import ApiModel
from app.rules.models import RuleSet


class RuleSourceSchema(ApiModel):
    url: HttpUrl
    retrieved_on: date


class TeamRulesSchema(ApiModel):
    driver_count: int
    constructor_count: int
    budget_tenths: int


class TransferRulesSchema(ApiModel):
    free_per_round: int
    maximum_carryover: int
    extra_transfer_penalty: int


class PricingRulesSchema(ApiModel):
    minimum_tenths: int
    maximum_tenths: int
    rolling_rounds: int


class QualifyingRulesSchema(ApiModel):
    result_points: dict[int, int]
    unclassified_points: int


class SprintRulesSchema(ApiModel):
    result_points: dict[int, int]
    position_gain_points: int
    position_loss_points: int
    maximum_position_loss: int
    overtake_points: int
    fastest_lap_points: int
    unclassified_points: int


class RaceRulesSchema(ApiModel):
    result_points: dict[int, int]
    position_gain_points: int
    position_loss_points: int
    overtake_points: int
    fastest_lap_points: int
    driver_of_the_day_points: int
    unclassified_points: int


class PitStopRulesSchema(ApiModel):
    under_2000_ms: int
    up_to_2199_ms: int
    up_to_2499_ms: int
    up_to_2999_ms: int
    over_3000_ms: int
    fastest_bonus: int
    world_record_bonus: int
    current_world_record_ms: int


class ConstructorRulesSchema(ApiModel):
    qualifying_stage_points: dict[str, int]
    qualifying_dsq_points: int
    sprint_dsq_points: int
    race_dsq_points: int
    pit_stops: PitStopRulesSchema


class RuleSetSchema(ApiModel):
    season: int
    version: str
    source: RuleSourceSchema
    team: TeamRulesSchema
    transfers: TransferRulesSchema
    pricing: PricingRulesSchema
    qualifying: QualifyingRulesSchema
    sprint: SprintRulesSchema
    race: RaceRulesSchema
    constructor: ConstructorRulesSchema
    chips: tuple[str, ...]


def rule_set_schema(rules: RuleSet) -> RuleSetSchema:
    return RuleSetSchema.model_validate(rules, from_attributes=True)

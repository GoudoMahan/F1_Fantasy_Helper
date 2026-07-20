from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from app.domain.enums import QualifyingStage, SessionStatus
from app.rules.models import RuleSet


@dataclass(frozen=True, kw_only=True)
class DriverWeekendInput:
    qualifying_position: int | None = None
    qualifying_status: SessionStatus = SessionStatus.CLASSIFIED
    sprint_start: int | None = None
    sprint_finish: int | None = None
    sprint_overtakes: int = 0
    sprint_fastest_lap: bool = False
    sprint_status: SessionStatus = SessionStatus.CLASSIFIED
    race_start: int | None = None
    race_finish: int | None = None
    race_overtakes: int = 0
    race_fastest_lap: bool = False
    driver_of_the_day: bool = False
    race_status: SessionStatus = SessionStatus.CLASSIFIED


@dataclass(frozen=True, kw_only=True)
class ConstructorWeekendInput:
    drivers: tuple[DriverWeekendInput, ...] = ()
    qualifying_stage: QualifyingStage | None = None
    qualifying_disqualifications: int = 0
    sprint_disqualifications: int = 0
    race_disqualifications: int = 0
    pit_stop_times_ms: tuple[int, ...] = ()
    fastest_pit_stop: bool = False
    new_world_record: bool = False


@dataclass(frozen=True)
class ScoreBreakdown:
    categories: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "categories", MappingProxyType(dict(self.categories)))

    @property
    def total(self) -> int:
        return sum(self.categories.values())


def _record(categories: dict[str, int], name: str, points: int) -> None:
    if points != 0:
        categories[name] = points


def score_qualifying(weekend: DriverWeekendInput, rules: RuleSet) -> dict[str, int]:
    categories: dict[str, int] = {}
    if weekend.qualifying_status is not SessionStatus.CLASSIFIED:
        _record(categories, "qualifying_result", rules.qualifying.unclassified_points)
        return categories
    if weekend.qualifying_position is None:
        return categories
    points = rules.qualifying.result_points.get(weekend.qualifying_position, 0)
    _record(categories, "qualifying_result", points)
    return categories


def score_sprint(weekend: DriverWeekendInput, rules: RuleSet) -> dict[str, int]:
    categories: dict[str, int] = {}
    has_sprint = (
        weekend.sprint_start is not None
        or weekend.sprint_status is not SessionStatus.CLASSIFIED
    )
    if not has_sprint:
        return categories
    if weekend.sprint_status is SessionStatus.CLASSIFIED and weekend.sprint_finish is not None:
        change = (weekend.sprint_start or weekend.sprint_finish) - weekend.sprint_finish
        points = change * rules.sprint.position_gain_points
        if change < 0:
            loss_points = change * abs(rules.sprint.position_loss_points)
            points = max(loss_points, rules.sprint.maximum_position_loss)
        label = "sprint_positions_gained" if points > 0 else "sprint_positions_lost"
        _record(categories, label, points)
    _record(categories, "sprint_overtakes", weekend.sprint_overtakes * rules.sprint.overtake_points)
    if weekend.sprint_fastest_lap:
        _record(categories, "sprint_fastest_lap", rules.sprint.fastest_lap_points)
    result = rules.sprint.unclassified_points
    if weekend.sprint_status is SessionStatus.CLASSIFIED and weekend.sprint_finish is not None:
        result = rules.sprint.result_points.get(weekend.sprint_finish, 0)
    _record(categories, "sprint_result", result)
    return categories


def score_race(weekend: DriverWeekendInput, rules: RuleSet) -> dict[str, int]:
    categories: dict[str, int] = {}
    has_race = weekend.race_start is not None or weekend.race_status is not SessionStatus.CLASSIFIED
    if not has_race:
        return categories
    if weekend.race_status is SessionStatus.CLASSIFIED and weekend.race_finish is not None:
        change = (weekend.race_start or weekend.race_finish) - weekend.race_finish
        points = change * rules.race.position_gain_points if change >= 0 else change
        label = "race_positions_gained" if points > 0 else "race_positions_lost"
        _record(categories, label, points)
    _record(categories, "race_overtakes", weekend.race_overtakes * rules.race.overtake_points)
    if weekend.race_fastest_lap:
        _record(categories, "race_fastest_lap", rules.race.fastest_lap_points)
    if weekend.driver_of_the_day:
        _record(categories, "driver_of_the_day", rules.race.driver_of_the_day_points)
    result = rules.race.unclassified_points
    if weekend.race_status is SessionStatus.CLASSIFIED and weekend.race_finish is not None:
        result = rules.race.result_points.get(weekend.race_finish, 0)
    _record(categories, "race_result", result)
    return categories


def score_driver(weekend: DriverWeekendInput, rules: RuleSet) -> ScoreBreakdown:
    categories = score_qualifying(weekend, rules)
    categories.update(score_sprint(weekend, rules))
    categories.update(score_race(weekend, rules))
    return ScoreBreakdown(categories)


def score_pit_stop(milliseconds: int, rules: RuleSet) -> int:
    pit_stops = rules.constructor.pit_stops
    if milliseconds < 2000:
        return pit_stops.under_2000_ms
    if milliseconds <= 2199:
        return pit_stops.up_to_2199_ms
    if milliseconds <= 2499:
        return pit_stops.up_to_2499_ms
    if milliseconds <= 2999:
        return pit_stops.up_to_2999_ms
    return pit_stops.over_3000_ms


def score_constructor(weekend: ConstructorWeekendInput, rules: RuleSet) -> ScoreBreakdown:
    categories: dict[str, int] = {}
    team_rules = rules.constructor
    for driver in weekend.drivers:
        for name, points in score_driver(driver, rules).categories.items():
            if name != "driver_of_the_day":
                categories[name] = categories.get(name, 0) + points
    if weekend.qualifying_stage is not None:
        stage_points = team_rules.qualifying_stage_points[weekend.qualifying_stage.value]
        _record(categories, "qualifying_stage", stage_points)
    disqualifications = (
        (
            "constructor_qualifying_dsq",
            weekend.qualifying_disqualifications,
            team_rules.qualifying_dsq_points,
        ),
        ("constructor_sprint_dsq", weekend.sprint_disqualifications, team_rules.sprint_dsq_points),
        ("constructor_race_dsq", weekend.race_disqualifications, team_rules.race_dsq_points),
    )
    for name, count, points in disqualifications:
        _record(categories, name, count * points)
    pit_points = sum(score_pit_stop(time, rules) for time in weekend.pit_stop_times_ms)
    _record(categories, "pit_stops", pit_points)
    if weekend.fastest_pit_stop:
        _record(categories, "fastest_pit_stop", team_rules.pit_stops.fastest_bonus)
    if weekend.new_world_record:
        _record(categories, "pit_stop_world_record", team_rules.pit_stops.world_record_bonus)
    return ScoreBreakdown(categories)

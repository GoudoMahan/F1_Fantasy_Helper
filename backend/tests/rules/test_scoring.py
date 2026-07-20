import pytest

from app.domain.enums import QualifyingStage, SessionStatus
from app.domain.scoring import (
    ConstructorWeekendInput,
    DriverWeekendInput,
    score_constructor,
    score_driver,
    score_pit_stop,
)
from app.rules.provider import RuleProvider


@pytest.fixture
def rule_set():
    return RuleProvider().get_rules(2026)


def test_scores_complete_race_weekend(rule_set) -> None:
    # Arrange
    weekend = DriverWeekendInput(
        qualifying_position=3,
        race_start=7,
        race_finish=3,
        race_overtakes=3,
        race_fastest_lap=True,
        driver_of_the_day=True,
    )

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.categories == {
        "qualifying_result": 8,
        "race_positions_gained": 4,
        "race_overtakes": 3,
        "race_fastest_lap": 10,
        "driver_of_the_day": 10,
        "race_result": 15,
    }
    assert result.total == 50


@pytest.mark.parametrize(
    "position, expected",
    [(1, 10), (10, 1), (11, 0), (20, 0)],
    ids=["pole", "tenth", "eleventh", "twentieth"],
)
def test_scores_qualifying_position(rule_set, position: int, expected: int) -> None:
    # Arrange
    weekend = DriverWeekendInput(qualifying_position=position)

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.total == expected


@pytest.mark.parametrize(
    "status",
    [SessionStatus.NOT_CLASSIFIED, SessionStatus.DISQUALIFIED, SessionStatus.NO_TIME],
)
def test_qualifying_without_a_time_scores_penalty(rule_set, status: SessionStatus) -> None:
    # Arrange
    weekend = DriverWeekendInput(qualifying_status=status)

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.categories == {"qualifying_result": -5}


def test_sprint_position_loss_is_capped_at_ten(rule_set) -> None:
    # Arrange
    weekend = DriverWeekendInput(
        sprint_start=1,
        sprint_finish=20,
        sprint_overtakes=2,
        sprint_fastest_lap=True,
    )

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.categories == {
        "sprint_positions_lost": -10,
        "sprint_overtakes": 2,
        "sprint_fastest_lap": 5,
    }
    assert result.total == -3


def test_race_dnf_keeps_earned_bonuses_and_uses_nc_penalty(rule_set) -> None:
    # Arrange
    weekend = DriverWeekendInput(
        race_start=4,
        race_overtakes=2,
        race_fastest_lap=True,
        race_status=SessionStatus.NOT_CLASSIFIED,
    )

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.categories == {
        "race_overtakes": 2,
        "race_fastest_lap": 10,
        "race_result": -20,
    }
    assert result.total == -8


def test_race_disqualification_uses_same_2026_penalty(rule_set) -> None:
    # Arrange
    weekend = DriverWeekendInput(race_status=SessionStatus.DISQUALIFIED)

    # Act
    result = score_driver(weekend, rule_set)

    # Assert
    assert result.categories == {"race_result": -20}


def test_constructor_combines_drivers_without_dotd_and_adds_team_points(rule_set) -> None:
    # Arrange
    weekend = ConstructorWeekendInput(
        drivers=(
            DriverWeekendInput(
                qualifying_position=1,
                race_start=1,
                race_finish=1,
                driver_of_the_day=True,
            ),
            DriverWeekendInput(qualifying_position=2, race_start=2, race_finish=2),
        ),
        qualifying_stage=QualifyingStage.BOTH_Q3,
        pit_stop_times_ms=(1950, 2300),
        fastest_pit_stop=True,
    )

    # Act
    result = score_constructor(weekend, rule_set)

    # Assert
    assert result.categories == {
        "qualifying_result": 19,
        "race_result": 43,
        "qualifying_stage": 10,
        "pit_stops": 25,
        "fastest_pit_stop": 5,
    }
    assert result.total == 102


@pytest.mark.parametrize(
    "milliseconds, expected",
    [(1999, 20), (2199, 10), (2499, 5), (2999, 2), (3001, 0)],
)
def test_scores_pit_stop_time_bands(rule_set, milliseconds: int, expected: int) -> None:
    # Arrange and Act
    points = score_pit_stop(milliseconds, rule_set)

    # Assert
    assert points == expected


def test_constructor_world_record_receives_both_bonuses(rule_set) -> None:
    # Arrange
    weekend = ConstructorWeekendInput(
        pit_stop_times_ms=(1790,),
        fastest_pit_stop=True,
        new_world_record=True,
    )

    # Act
    result = score_constructor(weekend, rule_set)

    # Assert
    assert result.categories == {
        "pit_stops": 20,
        "fastest_pit_stop": 5,
        "pit_stop_world_record": 15,
    }

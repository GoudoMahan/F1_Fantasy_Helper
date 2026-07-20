from datetime import date

import pytest

from app.rules.provider import RuleProvider, RuleSetNotFound


def test_loads_2026_rules() -> None:
    # Arrange and Act
    rules = RuleProvider().get_rules(2026)

    # Assert
    assert rules.version == "2026.1"
    assert rules.team.driver_count == 5
    assert rules.team.constructor_count == 2
    assert rules.team.budget_tenths == 1000
    assert rules.transfers.extra_transfer_penalty == -10
    assert rules.pricing.minimum_tenths == 30
    assert rules.pricing.maximum_tenths == 340


def test_rule_source_is_traceable() -> None:
    # Arrange and Act
    rules = RuleProvider().get_rules(2026)

    # Assert
    assert str(rules.source.url) == "https://fantasy.formula1.com/en/game-rules"
    assert rules.source.retrieved_on == date(2026, 7, 20)


def test_unknown_rule_version_raises_clear_error() -> None:
    # Arrange
    provider = RuleProvider()

    # Act and Assert
    with pytest.raises(RuleSetNotFound, match="2025"):
        provider.get_rules(2025)

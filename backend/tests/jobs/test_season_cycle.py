from app.jobs.season_cycle import parse_arguments


def test_parse_arguments_accepts_explicit_season_and_trigger() -> None:
    # Arrange / Act
    arguments = parse_arguments(["--season", "2026", "--trigger", "retry"])

    # Assert
    assert arguments.season == 2026
    assert arguments.trigger == "retry"

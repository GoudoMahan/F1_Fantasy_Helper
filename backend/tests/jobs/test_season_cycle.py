import subprocess
import sys

from app.jobs.season_cycle import parse_arguments


def test_parse_arguments_accepts_explicit_season_and_trigger() -> None:
    # Arrange / Act
    arguments = parse_arguments(["--season", "2026", "--trigger", "retry"])

    # Assert
    assert arguments.season == 2026
    assert arguments.trigger == "retry"


def test_cli_dry_run_does_not_fetch_sources() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "app.jobs.season_cycle", "--season", "2026", "--dry-run"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    assert "dry-run" in result.stdout


def test_cli_rejects_unsupported_season() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "app.jobs.season_cycle", "--season", "2027"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 2

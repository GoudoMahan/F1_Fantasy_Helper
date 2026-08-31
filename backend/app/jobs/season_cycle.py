import argparse
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime

from app.db import SessionFactory
from app.services.season_cycle import SeasonCycleService
from app.services.season_cycle_operations import due_rounds, production_operations
from app.sources.fantasy_public import FantasyPublicAdapter
from app.sources.official_results import OfficialResultsAdapter


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the local F1 Fantasy season cycle")
    parser.add_argument("--season", type=int, required=True, choices=range(2023, 2101))
    parser.add_argument("--trigger", choices=("scheduled", "manual", "retry"), default="manual")
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> None:
    values = parse_arguments(arguments)
    with SessionFactory() as session:
        clock = _utc_now
        service = SeasonCycleService(
            session=session,
            clock=clock,
            planner=lambda: due_rounds(clock),
            operations=production_operations(
                session, clock, FantasyPublicAdapter(), OfficialResultsAdapter()
            ),
            sleeper=lambda minutes: time.sleep(minutes * 60),
            notifier=windows_notifier,
        )
        run = service.start(values.season, values.trigger)
    print(f"season run {run.id}: {run.status}")


def windows_notifier(message: str) -> None:
    if sys.platform.startswith("win"):
        try:
            import winsound

            winsound.MessageBeep(winsound.MB_ICONHAND)
        except (ImportError, RuntimeError):
            pass
    print(f"Season cycle failed: {message}", file=sys.stderr)


def _utc_now() -> datetime:
    return datetime.now(UTC)


if __name__ == "__main__":
    main()

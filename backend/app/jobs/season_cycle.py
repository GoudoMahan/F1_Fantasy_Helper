import argparse
import logging
from collections.abc import Sequence
from datetime import UTC, datetime

from app.db import SessionFactory
from app.services.season_cycle_operations import due_rounds, production_cycle
from app.services.season_cycle_policy import SeasonCycleConflict


def parse_arguments(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the local F1 Fantasy season cycle")
    parser.add_argument("--season", type=int, required=True, choices=(2026,))
    parser.add_argument("--trigger", choices=("scheduled", "manual", "retry"), default="manual")
    parser.add_argument("--retry-run", type=int)
    parser.add_argument(
        "--dry-run", action="store_true", help="show calendar candidates without IO"
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> int:
    values = parse_arguments(arguments)
    if values.dry_run:
        print(f"dry-run candidates: {due_rounds(_utc_now)}")
        return 0
    try:
        with SessionFactory() as session:
            service = production_cycle(session, _utc_now)
            run = (
                service.retry(values.retry_run)
                if values.retry_run
                else service.start(values.season, values.trigger)
            )
            print(f"season run {run.id}: {run.status}")
            return 1 if run.status == "failed" else 0
    except SeasonCycleConflict:
        print("season cycle already running; skipped")
        return 0
    except Exception:
        logging.exception("Season cycle failed; verify database migration and local configuration")
        return 2


def _utc_now() -> datetime:
    return datetime.now(UTC)


if __name__ == "__main__":
    raise SystemExit(main())

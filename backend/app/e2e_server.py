import argparse
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from tempfile import gettempdir


def main(arguments: Sequence[str] | None = None) -> int:
    values = _parse_arguments(arguments)
    database_path = _database_target(values.database)
    fixed_now = _fixed_utc(values.now)
    expected_url = f"sqlite+pysqlite:///{database_path.as_posix()}"

    from app.config import settings

    if settings.database_url != expected_url:
        raise RuntimeError("F1FH_DATABASE_URL must match the isolated E2E database path")

    from app.db import Base, SessionFactory, engine
    from app.e2e_seed import seed_e2e_database
    from app.main import create_app

    try:
        Base.metadata.create_all(engine)
        with SessionFactory() as session:
            seed_e2e_database(session)
        application = create_app(session_factory=SessionFactory, clock=lambda: fixed_now)
        _serve(application)
        return 0
    finally:
        engine.dispose()
        _cleanup_database(database_path)


def _parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the isolated Playwright backend")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--now", required=True)
    return parser.parse_args(arguments)


def _database_target(value: Path) -> Path:
    target = value.resolve(strict=False)
    temp_root = Path(gettempdir()).resolve()
    if target.parent != temp_root or not target.name.startswith("f1fh-e2e-"):
        raise ValueError("E2E database must be a unique file in the system temp directory")
    if target.suffix != ".db" or target.exists():
        raise ValueError("E2E database target must be a new .db file")
    return target


def _fixed_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("E2E clock must include an explicit UTC offset")
    return parsed.astimezone(UTC)


def _serve(application) -> None:
    import uvicorn

    uvicorn.run(application, host="127.0.0.1", port=8000)


def _cleanup_database(database_path: Path) -> None:
    for path in (
        database_path,
        Path(f"{database_path}-wal"),
        Path(f"{database_path}-shm"),
    ):
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())

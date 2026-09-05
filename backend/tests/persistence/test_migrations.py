from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command

BACKEND_ROOT = Path(__file__).parents[2]
EXPECTED_TABLES = {
    "seasons",
    "events",
    "assets",
    "source_snapshots",
    "result_source_snapshots",
    "asset_snapshots",
    "session_results",
    "score_breakdowns",
    "derived_metrics",
    "season_runs",
    "season_run_steps",
    "season_leases",
    "backtest_summaries",
}


def test_initial_migration_upgrades_and_downgrades(tmp_path: Path) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'migration.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)

    # Act
    command.upgrade(config, "head")
    upgraded_tables = set(inspect(create_engine(database_url)).get_table_names())
    command.downgrade(config, "base")
    downgraded_tables = set(inspect(create_engine(database_url)).get_table_names())
    command.upgrade(config, "head")

    # Assert
    assert upgraded_tables >= EXPECTED_TABLES
    assert EXPECTED_TABLES.isdisjoint(downgraded_tables)


def test_migration_head_matches_models(tmp_path: Path) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from app.db import Base
    from app.persistence import models  # noqa: F401

    url = f"sqlite+pysqlite:///{(tmp_path / 'compare.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    with create_engine(url).connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_server_default": True})
        assert compare_metadata(context, Base.metadata) == []


def test_every_foreign_key_column_has_an_index(tmp_path: Path) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'indexes.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")
    inspector = inspect(create_engine(database_url))

    # Act and Assert
    for table_name in EXPECTED_TABLES:
        indexed_columns = {
            column
            for index in inspector.get_indexes(table_name)
            for column in index["column_names"]
        }
        for foreign_key in inspector.get_foreign_keys(table_name):
            assert set(foreign_key["constrained_columns"]) <= indexed_columns


def test_season_run_step_schema_tracks_round_retry_and_error_kind(tmp_path: Path) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'steps.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)

    # Act
    command.upgrade(config, "head")
    inspector = inspect(create_engine(database_url))
    columns = {column["name"] for column in inspector.get_columns("season_run_steps")}
    unique_constraints = inspector.get_unique_constraints("season_run_steps")

    # Assert
    assert {"round_number", "retry_count", "next_retry_at", "error_kind"} <= columns
    assert any(
        set(constraint["column_names"]) == {"season_run_id", "round_number", "step_name"}
        for constraint in unique_constraints
    )

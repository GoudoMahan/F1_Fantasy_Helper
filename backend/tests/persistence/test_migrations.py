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

    # Assert
    assert upgraded_tables >= EXPECTED_TABLES
    assert EXPECTED_TABLES.isdisjoint(downgraded_tables)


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

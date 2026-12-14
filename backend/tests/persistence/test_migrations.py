from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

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
    "recommendation_runs",
    "recommendation_lineups",
    "recommendation_lineup_assets",
}


@pytest.fixture(autouse=True)
def isolate_database_url_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("F1FH_DATABASE_URL", raising=False)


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


def test_migration_prefers_database_url_environment_variable(
    tmp_path: Path, monkeypatch
) -> None:
    # Arrange
    configured_url = f"sqlite+pysqlite:///{(tmp_path / 'configured.db').as_posix()}"
    environment_url = f"sqlite+pysqlite:///{(tmp_path / 'environment.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", configured_url)
    monkeypatch.setenv("F1FH_DATABASE_URL", environment_url)

    # Act
    command.upgrade(config, "head")

    # Assert
    assert set(inspect(create_engine(environment_url)).get_table_names()) >= EXPECTED_TABLES
    assert set(inspect(create_engine(configured_url)).get_table_names()).isdisjoint(
        EXPECTED_TABLES
    )


def test_migration_accepts_percent_in_database_url(tmp_path: Path, monkeypatch) -> None:
    # Arrange
    percent_directory = tmp_path / "percent%directory"
    percent_directory.mkdir()
    database_url = f"sqlite+pysqlite:///{(percent_directory / 'migration.db').as_posix()}"
    config = Config(BACKEND_ROOT / "alembic.ini")
    monkeypatch.setenv("F1FH_DATABASE_URL", database_url)

    # Act
    command.upgrade(config, "head")

    # Assert
    assert set(inspect(create_engine(database_url)).get_table_names()) >= EXPECTED_TABLES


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


def test_forecast_review_migration_backfills_existing_backtest_rows(tmp_path: Path) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'existing-backtest.db').as_posix()}"
    config = _migration_config(database_url)
    command.upgrade(config, "0007_season_run_orchestration")
    engine = create_engine(database_url)
    _insert_backtest_summary(engine)

    # Act
    command.upgrade(config, "head")
    upgraded_column = _round_details_column(engine)
    with engine.connect() as connection:
        first_value = connection.scalar(text("SELECT round_details_json FROM backtest_summaries"))
    command.downgrade(config, "0007_season_run_orchestration")
    downgraded_columns = {
        column["name"] for column in inspect(engine).get_columns("backtest_summaries")
    }
    downgraded_tables = set(inspect(engine).get_table_names())
    command.upgrade(config, "head")

    # Assert
    with engine.connect() as connection:
        second_value = connection.scalar(text("SELECT round_details_json FROM backtest_summaries"))
    assert upgraded_column["nullable"] is False
    assert upgraded_column["default"] is None
    assert first_value == "[]"
    assert "round_details_json" not in downgraded_columns
    assert {
        "recommendation_runs",
        "recommendation_lineups",
        "recommendation_lineup_assets",
    }.isdisjoint(downgraded_tables)
    assert second_value == "[]"


def test_recommendation_median_migration_preserves_legacy_null(tmp_path: Path) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'lineup-median.db').as_posix()}"
    config = _migration_config(database_url)
    command.upgrade(config, "0008_forecast_review_details")
    engine = create_engine(database_url)
    _insert_legacy_recommendation_lineup(engine)

    # Act
    command.upgrade(config, "head")
    with engine.connect() as connection:
        first_value = connection.scalar(text("SELECT median FROM recommendation_lineups"))
    command.downgrade(config, "0008_forecast_review_details")
    downgraded_columns = {
        column["name"] for column in inspect(engine).get_columns("recommendation_lineups")
    }
    command.upgrade(config, "head")

    # Assert
    with engine.connect() as connection:
        second_value = connection.scalar(text("SELECT median FROM recommendation_lineups"))
    median_column = next(
        column
        for column in inspect(engine).get_columns("recommendation_lineups")
        if column["name"] == "median"
    )
    assert first_value is None
    assert "median" not in downgraded_columns
    assert second_value is None
    assert median_column["nullable"] is True


def test_nullable_selection_migration_protects_unknown_values(tmp_path: Path) -> None:
    from sqlalchemy.orm import Session

    from app.persistence.models import AssetSnapshot
    from app.seed.load_seed import load_seed

    url = f"sqlite+pysqlite:///{(tmp_path / 'selection.db').as_posix()}"
    config = _migration_config(url)
    command.upgrade(config, "0009_recommendation_lineup_median")
    engine = create_engine(url)
    with Session(engine) as session:
        load_seed(session, BACKEND_ROOT / "app" / "seed" / "2026_round_11.json")

    command.upgrade(config, "head")
    with Session(engine) as session:
        assert session.query(AssetSnapshot).count() == 33
        session.query(AssetSnapshot).filter_by(id=1).update({"selection_percent": None})
        session.commit()

    with pytest.raises(RuntimeError, match="missing selection percentages"):
        command.downgrade(config, "0009_recommendation_lineup_median")
    with Session(engine) as session:
        assert session.get(AssetSnapshot, 1).selection_percent is None


def _migration_config(database_url: str) -> Config:
    config = Config(BACKEND_ROOT / "alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _insert_backtest_summary(engine) -> None:
    statement = text(
        """
        INSERT INTO backtest_summaries (
            model_version, strategy, through_round, input_fingerprint,
            generated_at, observation_count, mae, bias,
            interval_coverage, target_rounds, latest_bias_direction
        ) VALUES (
            'baseline-2026.1', 'balanced', 12, 'fixture',
            '2026-09-01 00:00:00', 1, 1.0, 0.0,
            1.0, '[12]', 'neutral'
        )
        """
    )
    with engine.begin() as connection:
        connection.execute(statement)


def _round_details_column(engine):
    return next(
        column
        for column in inspect(engine).get_columns("backtest_summaries")
        if column["name"] == "round_details_json"
    )


def _insert_legacy_recommendation_lineup(engine) -> None:
    statements = (
        "INSERT INTO seasons (id, year) VALUES (1, 2026)",
        "INSERT INTO events (id, season_id, round_number, name) VALUES (1, 1, 13, 'Round 13')",
        """
        INSERT INTO forecast_runs (
            id, event_id, generated_at, strategy, model_version, seed, input_fingerprint
        ) VALUES (1, 1, '2026-09-01 00:00:00', 'balanced', 'baseline-2026.1', 2026, 'legacy')
        """,
        """
        INSERT INTO recommendation_runs (
            id, forecast_run_id, generated_at, strategy, budget_tenths,
            locked_asset_ids_json, excluded_asset_ids_json, constraints_fingerprint
        ) VALUES (1, 1, '2026-09-01 00:00:00', 'balanced', 1000, '[]', '[]', 'legacy')
        """,
        """
        INSERT INTO recommendation_lineups (
            id, recommendation_run_id, rank, total_cost_tenths, expected,
            p10, p90, objective, legality_verified, explanations_json
        ) VALUES (1, 1, 1, 900, 77, 60, 90, 77, 1, '[]')
        """,
    )
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))

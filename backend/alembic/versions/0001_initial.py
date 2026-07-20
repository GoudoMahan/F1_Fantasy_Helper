"""Create the initial normalized F1 Fantasy schema."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def foreign_key(column: str, target: str) -> sa.Column:
    return sa.Column(column, PK, sa.ForeignKey(target, ondelete="RESTRICT"), nullable=False)


def create_core_tables() -> None:
    op.create_table(
        "seasons",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.UniqueConstraint("year", name="uq_seasons_year"),
    )
    op.create_table(
        "events",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("season_id", "seasons.id"),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.UniqueConstraint("season_id", "round_number", name="uq_events_season_id"),
    )
    op.create_index("ix_events_season_id", "events", ["season_id"])
    op.create_table(
        "assets",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("season_id", "seasons.id"),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("team_name", sa.String(120), nullable=False),
        sa.UniqueConstraint("season_id", "kind", "name", name="uq_assets_season_id"),
    )
    op.create_index("ix_assets_season_kind_name", "assets", ["season_id", "kind", "name"])


def create_snapshot_tables() -> None:
    op.create_table(
        "source_snapshots",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("season_id", "seasons.id"),
        foreign_key("event_id", "events.id"),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timestamp_precision", sa.String(20), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("parse_status", sa.String(30), nullable=False),
        sa.Column("confidence", sa.String(30), nullable=False),
        sa.UniqueConstraint("content_hash", name="uq_source_snapshots_content_hash"),
    )
    op.create_index("ix_source_snapshots_season_id", "source_snapshots", ["season_id"])
    op.create_index("ix_source_snapshots_event_id", "source_snapshots", ["event_id"])
    op.create_table(
        "asset_snapshots",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("source_snapshot_id", "source_snapshots.id"),
        foreign_key("asset_id", "assets.id"),
        foreign_key("event_id", "events.id"),
        sa.Column("price_tenths", sa.Integer(), nullable=False),
        sa.Column("season_points", sa.Integer(), nullable=False),
        sa.Column("selection_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("round_change_tenths", sa.Integer(), nullable=False),
        sa.CheckConstraint("price_tenths >= 0", name="ck_asset_snapshots_price_nonnegative"),
        sa.CheckConstraint(
            "selection_percent >= 0 AND selection_percent <= 100",
            name="ck_asset_snapshots_selection_bounded",
        ),
        sa.UniqueConstraint(
            "source_snapshot_id", "asset_id", name="uq_asset_snapshots_source_snapshot_id"
        ),
    )
    op.create_index(
        "ix_asset_snapshots_source_snapshot_id", "asset_snapshots", ["source_snapshot_id"]
    )
    op.create_index("ix_asset_snapshots_asset_event", "asset_snapshots", ["asset_id", "event_id"])
    op.create_index("ix_asset_snapshots_event_id", "asset_snapshots", ["event_id"])


def create_analysis_tables() -> None:
    create_session_results()
    create_score_breakdowns()
    create_derived_metrics()


def create_session_results() -> None:
    op.create_table(
        "session_results",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("event_id", "events.id"),
        foreign_key("asset_id", "assets.id"),
        sa.Column("session_type", sa.String(20), nullable=False),
        sa.Column("grid_position", sa.Integer()),
        sa.Column("finish_position", sa.Integer()),
        sa.Column("status", sa.String(30), nullable=False),
        sa.UniqueConstraint("event_id", "asset_id", "session_type"),
    )
    create_analysis_indexes("session_results")


def create_score_breakdowns() -> None:
    op.create_table(
        "score_breakdowns",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("event_id", "events.id"),
        foreign_key("asset_id", "assets.id"),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("rules_version", sa.String(30), nullable=False),
        sa.UniqueConstraint("event_id", "asset_id", "category", "rules_version"),
    )
    create_analysis_indexes("score_breakdowns")


def create_derived_metrics() -> None:
    op.create_table(
        "derived_metrics",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        foreign_key("event_id", "events.id"),
        foreign_key("asset_id", "assets.id"),
        sa.Column("metric_name", sa.String(60), nullable=False),
        sa.Column("metric_value", sa.Numeric(12, 4), nullable=False),
        sa.Column("model_version", sa.String(30), nullable=False),
        sa.UniqueConstraint("event_id", "asset_id", "metric_name", "model_version"),
    )
    create_analysis_indexes("derived_metrics")


def create_analysis_indexes(table: str) -> None:
    op.create_index(f"ix_{table}_event_id", table, ["event_id"])
    op.create_index(f"ix_{table}_asset_id", table, ["asset_id"])


def upgrade() -> None:
    create_core_tables()
    create_snapshot_tables()
    create_analysis_tables()


def downgrade() -> None:
    for table in ("derived_metrics", "score_breakdowns", "session_results"):
        op.drop_index(f"ix_{table}_asset_id", table_name=table)
        op.drop_index(f"ix_{table}_event_id", table_name=table)
        op.drop_table(table)
    op.drop_table("asset_snapshots")
    op.drop_table("source_snapshots")
    op.drop_table("assets")
    op.drop_table("events")
    op.drop_table("seasons")

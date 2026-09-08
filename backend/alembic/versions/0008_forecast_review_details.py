"""Persist recommendation reviews and cached backtest round details."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_forecast_review_details"
down_revision: str | None = "0007_season_run_orchestration"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    _create_recommendation_runs()
    _create_recommendation_lineups()
    _create_recommendation_lineup_assets()
    _add_round_details_cache()


def downgrade() -> None:
    with op.batch_alter_table("backtest_summaries") as batch:
        batch.drop_column("round_details_json")
    op.drop_table("recommendation_lineup_assets")
    op.drop_table("recommendation_lineups")
    op.drop_table("recommendation_runs")


def _create_recommendation_runs() -> None:
    op.create_table(
        "recommendation_runs",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "forecast_run_id",
            PK,
            sa.ForeignKey("forecast_runs.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("strategy", sa.String(20), nullable=False),
        sa.Column("budget_tenths", sa.Integer(), nullable=False),
        sa.Column("locked_asset_ids_json", sa.Text(), nullable=False),
        sa.Column("excluded_asset_ids_json", sa.Text(), nullable=False),
        sa.Column("constraints_fingerprint", sa.String(64), nullable=False),
        sa.CheckConstraint("budget_tenths >= 0", name="recommendation_budget_nonnegative"),
        sa.UniqueConstraint("forecast_run_id", "budget_tenths", "constraints_fingerprint"),
    )
    _create_foreign_key_index("recommendation_runs", "forecast_run_id")


def _create_recommendation_lineups() -> None:
    op.create_table(
        "recommendation_lineups",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "recommendation_run_id",
            PK,
            sa.ForeignKey("recommendation_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("total_cost_tenths", sa.Integer(), nullable=False),
        sa.Column("expected", sa.Numeric(12, 4), nullable=False),
        sa.Column("p10", sa.Numeric(12, 4), nullable=False),
        sa.Column("p90", sa.Numeric(12, 4), nullable=False),
        sa.Column("objective", sa.Numeric(12, 4), nullable=False),
        sa.Column("legality_verified", sa.Boolean(), nullable=False),
        sa.Column("explanations_json", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "total_cost_tenths >= 0", name="recommendation_total_cost_nonnegative"
        ),
        sa.UniqueConstraint("recommendation_run_id", "rank"),
    )
    _create_foreign_key_index("recommendation_lineups", "recommendation_run_id")


def _create_recommendation_lineup_assets() -> None:
    op.create_table(
        "recommendation_lineup_assets",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "lineup_id",
            PK,
            sa.ForeignKey("recommendation_lineups.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "asset_id",
            PK,
            sa.ForeignKey("assets.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("asset_kind", sa.String(20), nullable=False),
        sa.Column("slot_index", sa.Integer(), nullable=False),
        sa.Column("price_tenths", sa.Integer(), nullable=False),
        sa.Column("expected", sa.Numeric(12, 4), nullable=False),
        sa.Column("p10", sa.Numeric(12, 4), nullable=False),
        sa.Column("p90", sa.Numeric(12, 4), nullable=False),
        sa.CheckConstraint("price_tenths >= 0", name="recommendation_price_nonnegative"),
        sa.UniqueConstraint("lineup_id", "asset_id"),
        sa.UniqueConstraint("lineup_id", "asset_kind", "slot_index"),
    )
    _create_foreign_key_index("recommendation_lineup_assets", "lineup_id")
    _create_foreign_key_index("recommendation_lineup_assets", "asset_id")


def _create_foreign_key_index(table_name: str, column_name: str) -> None:
    op.create_index(f"ix_{table_name}_{column_name}", table_name, [column_name])


def _add_round_details_cache() -> None:
    with op.batch_alter_table("backtest_summaries") as batch:
        batch.add_column(sa.Column("round_details_json", sa.Text(), nullable=True))
    op.execute("UPDATE backtest_summaries SET round_details_json = '[]'")
    with op.batch_alter_table("backtest_summaries") as batch:
        batch.alter_column("round_details_json", nullable=False)

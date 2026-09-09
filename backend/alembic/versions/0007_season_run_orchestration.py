"""Persist seasonal-run orchestration state and reusable backtest summaries."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_season_run_orchestration"
down_revision: str | None = "0006_personal_strategy_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    _create_season_runs()
    _create_run_steps()
    _create_season_leases()
    _create_backtest_summaries()


def downgrade() -> None:
    op.drop_table("backtest_summaries")
    op.drop_table("season_leases")
    op.drop_table("season_run_steps")
    op.drop_table("season_runs")


def _create_season_runs() -> None:
    op.create_table(
        "season_runs",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "season_id",
            PK,
            sa.ForeignKey("seasons.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("round_number", sa.Integer()),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("trigger", sa.String(30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True)),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
    )
    op.create_index("ix_season_runs_season_id", "season_runs", ["season_id"])
    op.create_index("ix_season_runs_season_round", "season_runs", ["season_id", "round_number"])


def _create_run_steps() -> None:
    op.create_table(
        "season_run_steps",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "season_run_id",
            PK,
            sa.ForeignKey("season_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("step_name", sa.String(60), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()),
        sa.Column("error_kind", sa.String(40)),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("season_run_id", "round_number", "step_name"),
    )
    op.create_index("ix_season_run_steps_season_run_id", "season_run_steps", ["season_run_id"])
    op.create_index("ix_season_run_steps_status", "season_run_steps", ["status"])


def _create_season_leases() -> None:
    op.create_table(
        "season_leases",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column("season_id", PK, sa.ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_id", sa.String(120), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("season_id"),
    )
    op.create_index("ix_season_leases_season_id", "season_leases", ["season_id"])


def _create_backtest_summaries() -> None:
    op.create_table(
        "backtest_summaries",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column("model_version", sa.String(40), nullable=False),
        sa.Column("strategy", sa.String(20), nullable=False),
        sa.Column("through_round", sa.Integer(), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observation_count", sa.Integer(), nullable=False),
        sa.Column("mae", sa.Numeric(12, 4), nullable=False),
        sa.Column("bias", sa.Numeric(12, 4), nullable=False),
        sa.Column("interval_coverage", sa.Numeric(9, 6), nullable=False),
        sa.Column("target_rounds", sa.Text(), nullable=False),
        sa.Column("latest_bias_direction", sa.String(10), nullable=False),
        sa.UniqueConstraint("model_version", "strategy", "through_round", "input_fingerprint"),
    )

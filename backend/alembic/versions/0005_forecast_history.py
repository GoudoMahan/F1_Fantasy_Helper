"""Persist versioned forecast runs, inputs, predictions and reviews."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_forecast_history"
down_revision: str | None = "0004_snapshot_phases"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    _create_runs()
    _create_inputs()
    _create_predictions()
    _create_explanations()
    _create_reviews()


def downgrade() -> None:
    op.drop_table("forecast_reviews")
    op.drop_table("forecast_explanations")
    op.drop_table("forecast_predictions")
    op.drop_table("forecast_input_snapshots")
    op.drop_table("forecast_runs")


def _create_runs() -> None:
    op.create_table(
        "forecast_runs",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "event_id",
            PK,
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("strategy", sa.String(20), nullable=False),
        sa.Column("model_version", sa.String(40), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("input_fingerprint", sa.String(64), nullable=False),
        sa.UniqueConstraint(
            "event_id", "strategy", "model_version", "seed", "input_fingerprint"
        ),
    )
    op.create_index("ix_forecast_runs_event_id", "forecast_runs", ["event_id"])


def _create_inputs() -> None:
    op.create_table(
        "forecast_input_snapshots",
        sa.Column(
            "run_id",
            PK,
            sa.ForeignKey("forecast_runs.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "source_snapshot_id",
            PK,
            sa.ForeignKey("source_snapshots.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_forecast_inputs_snapshot_id",
        "forecast_input_snapshots",
        ["source_snapshot_id"],
    )


def _create_predictions() -> None:
    probability = sa.Numeric(9, 6)
    score = sa.Numeric(12, 4)
    op.create_table(
        "forecast_predictions",
        *_prediction_columns(probability, score),
        sa.UniqueConstraint("run_id", "asset_id"),
        sa.CheckConstraint(
            "negative_probability BETWEEN 0 AND 1",
            name="forecast_negative_probability_bounded",
        ),
        sa.CheckConstraint(
            "upside_probability BETWEEN 0 AND 1",
            name="forecast_upside_probability_bounded",
        ),
    )
    op.create_index("ix_forecast_predictions_run_id", "forecast_predictions", ["run_id"])
    op.create_index("ix_forecast_predictions_asset_id", "forecast_predictions", ["asset_id"])


def _prediction_columns(probability: sa.Numeric, score: sa.Numeric) -> tuple:
    return (
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "run_id",
            PK,
            sa.ForeignKey("forecast_runs.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("asset_id", PK, sa.ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False),
        *[
            sa.Column(name, score, nullable=False)
            for name in ("expected", "median", "p10", "p90", "volatility")
        ],
        sa.Column("negative_probability", probability, nullable=False),
        sa.Column("upside_probability", probability, nullable=False),
        sa.Column("confidence", sa.String(10), nullable=False),
        sa.Column("price_up_probability", probability, nullable=False),
        sa.Column("price_stay_probability", probability, nullable=False),
        sa.Column("price_down_probability", probability, nullable=False),
        sa.Column("price_confidence", sa.String(10), nullable=False),
    )


def _create_explanations() -> None:
    op.create_table(
        "forecast_explanations",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "prediction_id",
            PK,
            sa.ForeignKey("forecast_predictions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("impact", sa.Numeric(12, 4), nullable=False),
        sa.UniqueConstraint("prediction_id", "rank"),
    )
    op.create_index(
        "ix_forecast_explanations_prediction_id",
        "forecast_explanations",
        ["prediction_id"],
    )


def _create_reviews() -> None:
    op.create_table(
        "forecast_reviews",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "prediction_id",
            PK,
            sa.ForeignKey("forecast_predictions.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("actual_points", sa.Integer(), nullable=False),
        sa.Column("error", sa.Numeric(12, 4), nullable=False),
        sa.Column("within_interval", sa.Boolean(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_forecast_reviews_prediction_id", "forecast_reviews", ["prediction_id"])

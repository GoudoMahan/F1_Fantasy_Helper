from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

PRIMARY_KEY = BigInteger().with_variant(Integer, "sqlite")


class ForecastRunRecord(Base):
    __tablename__ = "forecast_runs"
    __table_args__ = (
        UniqueConstraint(
            "event_id", "strategy", "model_version", "seed", "input_fingerprint"
        ),
        Index("ix_forecast_runs_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id", ondelete="RESTRICT"))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    strategy: Mapped[str] = mapped_column(String(20))
    model_version: Mapped[str] = mapped_column(String(40))
    seed: Mapped[int] = mapped_column(Integer)
    input_fingerprint: Mapped[str] = mapped_column(String(64))


class ForecastInputSnapshotRecord(Base):
    __tablename__ = "forecast_input_snapshots"
    __table_args__ = (Index("ix_forecast_inputs_snapshot_id", "source_snapshot_id"),)

    run_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_runs.id", ondelete="RESTRICT"), primary_key=True
    )
    source_snapshot_id: Mapped[int] = mapped_column(
        ForeignKey("source_snapshots.id", ondelete="RESTRICT"), primary_key=True
    )


class ForecastPredictionRecord(Base):
    __tablename__ = "forecast_predictions"
    __table_args__ = (
        UniqueConstraint("run_id", "asset_id"),
        Index("ix_forecast_predictions_run_id", "run_id"),
        Index("ix_forecast_predictions_asset_id", "asset_id"),
        CheckConstraint(
            "negative_probability BETWEEN 0 AND 1",
            name="forecast_negative_probability_bounded",
        ),
        CheckConstraint(
            "upside_probability BETWEEN 0 AND 1",
            name="forecast_upside_probability_bounded",
        ),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id", ondelete="RESTRICT"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"))
    expected: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    median: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    p10: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    p90: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    volatility: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    negative_probability: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    upside_probability: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    confidence: Mapped[str] = mapped_column(String(10))
    price_up_probability: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    price_stay_probability: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    price_down_probability: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    price_confidence: Mapped[str] = mapped_column(String(10))


class ForecastExplanationRecord(Base):
    __tablename__ = "forecast_explanations"
    __table_args__ = (
        UniqueConstraint("prediction_id", "rank"),
        Index("ix_forecast_explanations_prediction_id", "prediction_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    prediction_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_predictions.id", ondelete="RESTRICT")
    )
    rank: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(120))
    impact: Mapped[Decimal] = mapped_column(Numeric(12, 4))


class ForecastReviewRecord(Base):
    __tablename__ = "forecast_reviews"
    __table_args__ = (Index("ix_forecast_reviews_prediction_id", "prediction_id"),)

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    prediction_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_predictions.id", ondelete="RESTRICT"), unique=True
    )
    actual_points: Mapped[int] = mapped_column(Integer)
    error: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    within_interval: Mapped[bool] = mapped_column(Boolean)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

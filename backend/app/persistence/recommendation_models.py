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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

PRIMARY_KEY = BigInteger().with_variant(Integer, "sqlite")


class RecommendationRunRecord(Base):
    __tablename__ = "recommendation_runs"
    __table_args__ = (
        UniqueConstraint("forecast_run_id", "budget_tenths", "constraints_fingerprint"),
        Index("ix_recommendation_runs_forecast_run_id", "forecast_run_id"),
        CheckConstraint("budget_tenths >= 0", name="recommendation_budget_nonnegative"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    forecast_run_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_runs.id", ondelete="RESTRICT"), nullable=False
    )
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    strategy: Mapped[str] = mapped_column(String(20), nullable=False)
    budget_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    locked_asset_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    excluded_asset_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    constraints_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)


class RecommendationLineupRecord(Base):
    __tablename__ = "recommendation_lineups"
    __table_args__ = (
        UniqueConstraint("recommendation_run_id", "rank"),
        Index("ix_recommendation_lineups_recommendation_run_id", "recommendation_run_id"),
        CheckConstraint("total_cost_tenths >= 0", name="recommendation_total_cost_nonnegative"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    recommendation_run_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_runs.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    total_cost_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    expected: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    p10: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    median: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    p90: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    objective: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    legality_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    explanations_json: Mapped[str] = mapped_column(Text, nullable=False)


class RecommendationLineupAssetRecord(Base):
    __tablename__ = "recommendation_lineup_assets"
    __table_args__ = (
        UniqueConstraint("lineup_id", "asset_id"),
        UniqueConstraint("lineup_id", "asset_kind", "slot_index"),
        Index("ix_recommendation_lineup_assets_lineup_id", "lineup_id"),
        Index("ix_recommendation_lineup_assets_asset_id", "asset_id"),
        CheckConstraint("price_tenths >= 0", name="recommendation_price_nonnegative"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    lineup_id: Mapped[int] = mapped_column(
        ForeignKey("recommendation_lineups.id", ondelete="CASCADE"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    asset_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False)
    price_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    expected: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    p10: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    p90: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)

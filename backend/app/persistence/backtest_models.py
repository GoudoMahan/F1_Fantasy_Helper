from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, DateTime, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

PRIMARY_KEY = BigInteger().with_variant(Integer, "sqlite")


class BacktestSummaryRecord(Base):
    __tablename__ = "backtest_summaries"
    __table_args__ = (
        UniqueConstraint("model_version", "strategy", "through_round", "input_fingerprint"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    strategy: Mapped[str] = mapped_column(String(20), nullable=False)
    through_round: Mapped[int] = mapped_column(Integer, nullable=False)
    input_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    mae: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    bias: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    interval_coverage: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False)
    target_rounds: Mapped[str] = mapped_column(Text, nullable=False)
    latest_bias_direction: Mapped[str] = mapped_column(String(10), nullable=False)
    round_details_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

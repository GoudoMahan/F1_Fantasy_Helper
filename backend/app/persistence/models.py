from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.domain.assets import AssetKind

PRIMARY_KEY = BigInteger().with_variant(Integer, "sqlite")


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    year: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("season_id", "round_number"),
        Index("ix_events_season_id", "season_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False
    )
    round_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class AssetRecord(Base):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("season_id", "kind", "name"),
        Index("ix_assets_season_kind_name", "season_id", "kind", "name"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False
    )
    kind: Mapped[AssetKind] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    team_name: Mapped[str] = mapped_column(String(120), nullable=False)


class SourceSnapshot(Base):
    __tablename__ = "source_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "snapshot_phase",
            "content_hash",
            name="uq_source_snapshots_event_phase_hash",
        ),
        Index("ix_source_snapshots_season_id", "season_id"),
        Index("ix_source_snapshots_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False
    )
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timestamp_precision: Mapped[str] = mapped_column(String(20), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_phase: Mapped[str] = mapped_column(String(20), nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    parse_status: Mapped[str] = mapped_column(String(30), nullable=False)
    confidence: Mapped[str] = mapped_column(String(30), nullable=False)


class AssetSnapshot(Base):
    __tablename__ = "asset_snapshots"
    __table_args__ = (
        UniqueConstraint("source_snapshot_id", "asset_id"),
        CheckConstraint("price_tenths >= 0", name="price_nonnegative"),
        CheckConstraint(
            "selection_percent >= 0 AND selection_percent <= 100", name="selection_bounded"
        ),
        Index("ix_asset_snapshots_asset_event", "asset_id", "event_id"),
        Index("ix_asset_snapshots_source_snapshot_id", "source_snapshot_id"),
        Index("ix_asset_snapshots_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    source_snapshot_id: Mapped[int] = mapped_column(
        ForeignKey("source_snapshots.id", ondelete="RESTRICT"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    price_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    season_points: Mapped[int] = mapped_column(Integer, nullable=False)
    selection_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    round_change_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    round_points: Mapped[int | None] = mapped_column(Integer)
    asset: Mapped[AssetRecord] = relationship(lazy="raise")


class SessionResult(Base):
    __tablename__ = "session_results"
    __table_args__ = (
        UniqueConstraint("event_id", "asset_id", "session_type"),
        Index("ix_session_results_event_id", "event_id"),
        Index("ix_session_results_asset_id", "asset_id"),
        Index("ix_session_results_result_source_snapshot_id", "result_source_snapshot_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    result_source_snapshot_id: Mapped[int | None] = mapped_column(
        ForeignKey("result_source_snapshots.id", ondelete="RESTRICT")
    )
    session_type: Mapped[str] = mapped_column(String(20), nullable=False)
    grid_position: Mapped[int | None] = mapped_column(Integer)
    finish_position: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(30), nullable=False)


class ScoreBreakdownRecord(Base):
    __tablename__ = "score_breakdowns"
    __table_args__ = (
        UniqueConstraint("event_id", "asset_id", "category", "rules_version"),
        Index("ix_score_breakdowns_event_id", "event_id"),
        Index("ix_score_breakdowns_asset_id", "asset_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    rules_version: Mapped[str] = mapped_column(String(30), nullable=False)


class DerivedMetric(Base):
    __tablename__ = "derived_metrics"
    __table_args__ = (
        UniqueConstraint("event_id", "asset_id", "metric_name", "model_version"),
        Index("ix_derived_metrics_event_id", "event_id"),
        Index("ix_derived_metrics_asset_id", "asset_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    metric_name: Mapped[str] = mapped_column(String(60), nullable=False)
    metric_value: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    model_version: Mapped[str] = mapped_column(String(30), nullable=False)


from app.persistence import backtest_models as _backtest_models  # noqa: E402, F401
from app.persistence import forecast_models as _forecast_models  # noqa: E402, F401
from app.persistence import personal_team_models as _personal_team_models  # noqa: E402, F401
from app.persistence import recommendation_models as _recommendation_models  # noqa: E402, F401
from app.persistence import result_models as _result_models  # noqa: E402, F401
from app.persistence import season_run_models as _season_run_models  # noqa: E402, F401

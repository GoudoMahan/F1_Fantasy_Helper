from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

PRIMARY_KEY = BigInteger().with_variant(Integer, "sqlite")


class PersonalTeamRecord(Base):
    __tablename__ = "personal_teams"

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    budget_tenths: Mapped[int] = mapped_column(Integer, nullable=False)
    active_chip: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PersonalTeamAssetRecord(Base):
    __tablename__ = "personal_team_assets"
    __table_args__ = (
        UniqueConstraint("personal_team_id", "asset_id"),
        Index("ix_personal_team_assets_team_id", "personal_team_id"),
        Index("ix_personal_team_assets_asset_id", "asset_id"),
    )

    id: Mapped[int] = mapped_column(PRIMARY_KEY, primary_key=True, autoincrement=True)
    personal_team_id: Mapped[int] = mapped_column(
        ForeignKey("personal_teams.id", ondelete="CASCADE"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False
    )
    slot_kind: Mapped[str] = mapped_column(String(20), nullable=False)

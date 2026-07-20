"""Add local personal teams.

Revision ID: 0002_personal_teams
Revises: 0001_initial
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_personal_teams"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
ID_TYPE = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "personal_teams",
        sa.Column("id", ID_TYPE, nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("budget_tenths", sa.Integer(), nullable=False),
        sa.Column("active_chip", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_personal_teams")),
        sa.UniqueConstraint("name", name=op.f("uq_personal_teams_name")),
    )
    op.create_table(
        "personal_team_assets",
        sa.Column("id", ID_TYPE, nullable=False),
        sa.Column("personal_team_id", ID_TYPE, nullable=False),
        sa.Column("asset_id", ID_TYPE, nullable=False),
        sa.Column("slot_kind", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"],
            ["assets.id"],
            name=op.f("fk_personal_team_assets_asset_id_assets"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["personal_team_id"],
            ["personal_teams.id"],
            name=op.f("fk_personal_team_assets_personal_team_id_personal_teams"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_personal_team_assets")),
        sa.UniqueConstraint(
            "personal_team_id",
            "asset_id",
            name=op.f("uq_personal_team_assets_personal_team_id"),
        ),
    )
    op.create_index(
        "ix_personal_team_assets_team_id",
        "personal_team_assets",
        ["personal_team_id"],
    )
    op.create_index(
        "ix_personal_team_assets_asset_id",
        "personal_team_assets",
        ["asset_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_personal_team_assets_asset_id", table_name="personal_team_assets")
    op.drop_index("ix_personal_team_assets_team_id", table_name="personal_team_assets")
    op.drop_table("personal_team_assets")
    op.drop_table("personal_teams")

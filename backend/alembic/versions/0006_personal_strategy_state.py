"""Track personal-team transfers, Boost and used Chips."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_personal_strategy_state"
down_revision: str | None = "0005_forecast_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    _add_strategy_columns()
    _create_chip_table()


def _add_strategy_columns() -> None:
    with op.batch_alter_table("personal_teams") as batch:
        batch.add_column(
            sa.Column("free_transfers", sa.Integer(), nullable=False, server_default="2")
        )
        batch.add_column(sa.Column("boosted_driver_id", PK, nullable=True))
        batch.create_foreign_key(
            "fk_personal_teams_boosted_driver_id_assets",
            "assets",
            ["boosted_driver_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.alter_column("free_transfers", server_default=None)
    op.create_index(
        "ix_personal_teams_boosted_driver_id",
        "personal_teams",
        ["boosted_driver_id"],
    )


def _create_chip_table() -> None:
    op.create_table(
        "personal_team_chips",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "personal_team_id",
            PK,
            sa.ForeignKey("personal_teams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chip_name", sa.String(40), nullable=False),
        sa.UniqueConstraint("personal_team_id", "chip_name"),
    )
    op.create_index(
        "ix_personal_team_chips_team_id",
        "personal_team_chips",
        ["personal_team_id"],
    )


def downgrade() -> None:
    op.drop_table("personal_team_chips")
    op.drop_index("ix_personal_teams_boosted_driver_id", table_name="personal_teams")
    with op.batch_alter_table("personal_teams") as batch:
        batch.drop_constraint(
            "fk_personal_teams_boosted_driver_id_assets",
            type_="foreignkey",
        )
        batch.drop_column("boosted_driver_id")
        batch.drop_column("free_transfers")

"""Preserve missing selection percentages for substitute drivers."""

import sqlalchemy as sa

from alembic import op

revision = "0010_nullable_selection"
down_revision = "0009_recommendation_lineup_median"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("asset_snapshots") as batch:
        batch.alter_column("selection_percent", existing_type=sa.Numeric(5, 2), nullable=True)


def downgrade() -> None:
    # The previous schema cannot represent missing values. Never invent a 0% observation.
    missing = op.get_bind().scalar(
        sa.text("SELECT 1 FROM asset_snapshots WHERE selection_percent IS NULL LIMIT 1")
    )
    if missing:
        raise RuntimeError("Restore missing selection percentages before downgrading to 0009")
    with op.batch_alter_table("asset_snapshots") as batch:
        batch.alter_column("selection_percent", existing_type=sa.Numeric(5, 2), nullable=False)

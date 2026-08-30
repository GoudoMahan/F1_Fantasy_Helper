"""Track Fantasy snapshot phase and official round points."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_snapshot_phases"
down_revision: str | None = "0003_official_result_sources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("source_snapshots") as batch:
        batch.add_column(
            sa.Column(
                "snapshot_phase",
                sa.String(20),
                nullable=False,
                server_default="unknown",
            )
        )
        batch.drop_constraint("uq_source_snapshots_content_hash", type_="unique")
        batch.create_unique_constraint(
            "uq_source_snapshots_event_phase_hash",
            ["event_id", "snapshot_phase", "content_hash"],
        )
    with op.batch_alter_table("asset_snapshots") as batch:
        batch.add_column(sa.Column("round_points", sa.Integer(), nullable=True))
    with op.batch_alter_table("source_snapshots") as batch:
        batch.alter_column("snapshot_phase", server_default=None)


def downgrade() -> None:
    with op.batch_alter_table("asset_snapshots") as batch:
        batch.drop_column("round_points")
    with op.batch_alter_table("source_snapshots") as batch:
        batch.drop_constraint("uq_source_snapshots_event_phase_hash", type_="unique")
        batch.create_unique_constraint(
            "uq_source_snapshots_content_hash", ["content_hash"]
        )
        batch.drop_column("snapshot_phase")

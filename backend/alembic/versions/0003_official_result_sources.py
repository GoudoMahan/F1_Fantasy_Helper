"""Add provenance for official session results."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_official_result_sources"
down_revision: str | None = "0002_personal_teams"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "result_source_snapshots",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column(
            "event_id",
            PK,
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("session_type", sa.String(30), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("parse_status", sa.String(30), nullable=False),
        sa.Column("confidence", sa.String(30), nullable=False),
        sa.UniqueConstraint(
            "event_id",
            "session_type",
            "content_hash",
            name="uq_result_source_snapshots_event_id",
        ),
    )
    op.create_index(
        "ix_result_source_snapshots_event_id", "result_source_snapshots", ["event_id"]
    )
    op.create_index(
        "ix_result_source_snapshots_event_session",
        "result_source_snapshots",
        ["event_id", "session_type"],
    )
    with op.batch_alter_table("session_results") as batch:
        batch.add_column(sa.Column("result_source_snapshot_id", PK, nullable=True))
        batch.create_foreign_key(
            "fk_session_results_result_source_snapshot_id_result_source_snapshots",
            "result_source_snapshots",
            ["result_source_snapshot_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_index(
            "ix_session_results_result_source_snapshot_id", ["result_source_snapshot_id"]
        )


def downgrade() -> None:
    with op.batch_alter_table("session_results") as batch:
        batch.drop_index("ix_session_results_result_source_snapshot_id")
        batch.drop_constraint(
            "fk_session_results_result_source_snapshot_id_result_source_snapshots",
            type_="foreignkey",
        )
        batch.drop_column("result_source_snapshot_id")
    op.drop_index(
        "ix_result_source_snapshots_event_session", table_name="result_source_snapshots"
    )
    op.drop_index("ix_result_source_snapshots_event_id", table_name="result_source_snapshots")
    op.drop_table("result_source_snapshots")

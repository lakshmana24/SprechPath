"""Add kind and scenario_id columns to sessions table for simulations.

Revision ID: 0009_session_kind
Revises: 0008_session_cards
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0009_session_kind"
down_revision: Union[str, Sequence[str], None] = "0008_session_cards"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add kind ('exam'|'simulation') and nullable scenario_id to sessions."""
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(
            sa.Column(
                "kind",
                sa.String(length=16),
                nullable=False,
                server_default="exam",
            )
        )
        batch.add_column(sa.Column("scenario_id", sa.String(length=64), nullable=True))
        batch.create_index("ix_sessions_kind", ["kind"])
        batch.create_index("ix_sessions_scenario_id", ["scenario_id"])


def downgrade() -> None:
    """Drop kind and scenario_id columns and indexes from sessions."""
    with op.batch_alter_table("sessions") as batch:
        batch.drop_index("ix_sessions_scenario_id")
        batch.drop_index("ix_sessions_kind")
        batch.drop_column("scenario_id")
        batch.drop_column("kind")

"""Add evaluations_json column to attempts table (no audio columns).

Revision ID: 0005_attempt_evaluations
Revises: 0004_attempt_play_counts
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_attempt_evaluations"
down_revision: Union[str, Sequence[str], None] = "0004_attempt_play_counts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add persistent Schreiben task evaluation storage on attempts."""
    op.add_column("attempts", sa.Column("evaluations_json", sa.Text(), nullable=True))


def downgrade() -> None:
    """Remove evaluations_json column from attempts."""
    op.drop_column("attempts", "evaluations_json")

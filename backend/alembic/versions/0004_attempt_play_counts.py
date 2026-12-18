"""Add play_counts_json column to attempts table (no audio columns).

Revision ID: 0004_attempt_play_counts
Revises: 0003_session_voices
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_attempt_play_counts"
down_revision: Union[str, Sequence[str], None] = "0003_session_voices"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add persistent Hören play-count tracking column to attempts."""
    op.add_column("attempts", sa.Column("play_counts_json", sa.Text(), nullable=True))


def downgrade() -> None:
    """Remove play_counts_json column from attempts."""
    op.drop_column("attempts", "play_counts_json")

"""Add voice_seed and voice_assignment_json columns to sessions table.

Revision ID: 0003_session_voices
Revises: 0002_attempts_and_mistakes
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_session_voices"
down_revision: Union[str, Sequence[str], None] = "0002_attempts_and_mistakes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add reproducible voice assignment metadata columns to sessions."""
    op.add_column("sessions", sa.Column("voice_seed", sa.Integer(), nullable=True))
    op.add_column("sessions", sa.Column("voice_assignment_json", sa.Text(), nullable=True))


def downgrade() -> None:
    """Remove voice metadata columns from sessions."""
    op.drop_column("sessions", "voice_assignment_json")
    op.drop_column("sessions", "voice_seed")

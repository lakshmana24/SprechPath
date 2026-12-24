"""Add card_assignment_json column to sessions table.

Revision ID: 0008_session_cards
Revises: 0007_profile_id
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_session_cards"
down_revision: Union[str, Sequence[str], None] = "0007_profile_id"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add nullable card_assignment_json column to sessions for Sprechen LRU tracking."""
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(sa.Column("card_assignment_json", sa.Text(), nullable=True))


def downgrade() -> None:
    """Remove card_assignment_json column from sessions."""
    with op.batch_alter_table("sessions") as batch:
        batch.drop_column("card_assignment_json")

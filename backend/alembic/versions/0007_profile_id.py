"""Add profile_id column to sessions, attempts, and mock_exams.

Revision ID: 0007_profile_id
Revises: 0006_mock_exams
Create Date: 2026-12-24
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_profile_id"
down_revision: Union[str, Sequence[str], None] = "0006_mock_exams"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add profile_id column defaulting to 'de-goethe-a2' across core tables."""
    with op.batch_alter_table("sessions") as batch:
        batch.add_column(
            sa.Column(
                "profile_id",
                sa.String(length=64),
                nullable=False,
                server_default="de-goethe-a2",
            )
        )
        batch.create_index("ix_sessions_profile_id", ["profile_id"])

    with op.batch_alter_table("attempts") as batch:
        batch.add_column(
            sa.Column(
                "profile_id",
                sa.String(length=64),
                nullable=False,
                server_default="de-goethe-a2",
            )
        )
        batch.create_index("ix_attempts_profile_id", ["profile_id"])

    with op.batch_alter_table("mock_exams") as batch:
        batch.add_column(
            sa.Column(
                "profile_id",
                sa.String(length=64),
                nullable=False,
                server_default="de-goethe-a2",
            )
        )
        batch.create_index("ix_mock_exams_profile_id", ["profile_id"])


def downgrade() -> None:
    """Drop profile_id columns and indexes."""
    with op.batch_alter_table("mock_exams") as batch:
        batch.drop_index("ix_mock_exams_profile_id")
        batch.drop_column("profile_id")

    with op.batch_alter_table("attempts") as batch:
        batch.drop_index("ix_attempts_profile_id")
        batch.drop_column("profile_id")

    with op.batch_alter_table("sessions") as batch:
        batch.drop_index("ix_sessions_profile_id")
        batch.drop_column("profile_id")

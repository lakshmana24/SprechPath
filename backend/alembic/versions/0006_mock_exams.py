"""Add mock_exams table (no audio columns).

Revision ID: 0006_mock_exams
Revises: 0005_attempt_evaluations
Create Date: 2026-12-23
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_mock_exams"
down_revision: Union[str, Sequence[str], None] = "0005_attempt_evaluations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create mock_exams table linking all 4 Goethe A2 exam modules."""
    op.create_table(
        "mock_exams",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_display_name", sa.String(length=64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lesen_attempt_id", sa.String(length=36), nullable=True),
        sa.Column("hoeren_attempt_id", sa.String(length=36), nullable=True),
        sa.Column("schreiben_attempt_id", sa.String(length=36), nullable=True),
        sa.Column("sprechen_session_id", sa.String(length=36), nullable=True),
        sa.Column("total_score", sa.Float(), nullable=True),
        sa.Column("passed", sa.Boolean(), nullable=True),
        sa.Column("breakdown_json", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_mock_exams_user_display_name", "mock_exams", ["user_display_name"]
    )


def downgrade() -> None:
    """Drop mock_exams table."""
    op.drop_index("ix_mock_exams_user_display_name", table_name="mock_exams")
    op.drop_table("mock_exams")

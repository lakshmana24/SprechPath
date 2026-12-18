"""Add attempts and mistakes tables (no audio columns).

Revision ID: 0002_attempts_and_mistakes
Revises: 0001_initial
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_attempts_and_mistakes"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create attempts and mistakes tables."""
    op.create_table(
        "attempts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_display_name", sa.String(length=64), nullable=False),
        sa.Column("module", sa.String(length=16), nullable=False),
        sa.Column("set_id", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_score", sa.Float(), nullable=True),
        sa.Column("scaled_score", sa.Float(), nullable=True),
        sa.Column("answers_json", sa.Text(), nullable=False),
        sa.Column("voice_assignment_json", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "mode IN ('practice', 'exam', 'mock')",
            name="ck_attempts_mode",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_attempts_user_display_name", "attempts", ["user_display_name"])

    op.create_table(
        "mistakes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_display_name", sa.String(length=64), nullable=False),
        sa.Column("module", sa.String(length=16), nullable=False),
        sa.Column("item_id", sa.String(length=64), nullable=False),
        sa.Column("user_answer", sa.Text(), nullable=False),
        sa.Column("correct_answer", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_mistakes_user_display_name", "mistakes", ["user_display_name"])


def downgrade() -> None:
    """Drop mistakes and attempts tables."""
    op.drop_index("ix_mistakes_user_display_name", table_name="mistakes")
    op.drop_table("mistakes")
    op.drop_index("ix_attempts_user_display_name", table_name="attempts")
    op.drop_table("attempts")

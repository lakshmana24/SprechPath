"""Create user_exams table and backfill any empty profile_id values.

Revision ID: 0010_user_exams
Revises: 0009_session_kind
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_user_exams"
down_revision: Union[str, Sequence[str], None] = "0009_session_kind"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create user_exams enrollment table and ensure result tables carry profile_id."""
    inspector = sa.inspect(op.get_bind())
    if "user_exams" not in inspector.get_table_names():
        op.create_table(
            "user_exams",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.String(length=64), nullable=False),
            sa.Column("profile_id", sa.String(length=64), nullable=False),
            sa.Column("enrolled_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.UniqueConstraint("user_id", "profile_id", name="uq_user_exams_user_profile"),
        )
        op.create_index("ix_user_exams_user_id", "user_exams", ["user_id"])
        op.create_index("ix_user_exams_profile_id", "user_exams", ["profile_id"])

    # Defensive backfill if any legacy rows lacked profile_id.
    for table in ("attempts", "sessions", "mock_exams"):
        op.execute(
            sa.text(
                f"UPDATE {table} SET profile_id = 'de-goethe-a2' "
                "WHERE profile_id IS NULL OR TRIM(profile_id) = ''"
            )
        )


def downgrade() -> None:
    """Drop user_exams enrollment table."""
    op.drop_index("ix_user_exams_profile_id", table_name="user_exams")
    op.drop_index("ix_user_exams_user_id", table_name="user_exams")
    op.drop_table("user_exams")

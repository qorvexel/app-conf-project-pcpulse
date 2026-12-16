"""Add users, bearer sessions and owned measurement reports without changing legacy reports."""

import sqlalchemy as sa
from alembic import op

revision = "20261216_mvp"
down_revision = "967bbe1da723"  # pragma: allowlist secret
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(32), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(256), nullable=False),
    )
    op.create_table(
        "auth_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_table(
        "measurement_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("cpu_percent", sa.Integer(), nullable=False),
        sa.Column("gpu_percent", sa.Integer(), nullable=False),
        sa.Column("ram_percent", sa.Integer(), nullable=False),
        sa.Column("fps", sa.Integer(), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.UniqueConstraint(
            "user_id", "title", name="uq_measurement_report_owner_title"
        ),
    )
    op.create_index(
        "ix_measurement_reports_owner_id", "measurement_reports", ["user_id", "id"]
    )


def downgrade() -> None:
    op.drop_table("measurement_reports")
    op.drop_table("auth_sessions")
    op.drop_table("users")

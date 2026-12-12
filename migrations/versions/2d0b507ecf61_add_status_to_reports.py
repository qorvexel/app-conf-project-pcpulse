"""Add status to reports.

Revision ID: 2d0b507ecf61
Revises: 967bbe1da723
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "2d0b507ecf61"  # pragma: allowlist secret
down_revision: str | Sequence[str] | None = "967bbe1da723"  # pragma: allowlist secret
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the report status with a default for existing rows."""
    op.add_column(
        "reports",
        sa.Column("status", sa.String(20), nullable=False, server_default="new"),
    )


def downgrade() -> None:
    """Remove the report status."""
    op.drop_column("reports", "status")

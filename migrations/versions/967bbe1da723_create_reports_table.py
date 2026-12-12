"""Create reports table.

Revision ID: 967bbe1da723
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "967bbe1da723"  # pragma: allowlist secret
down_revision: str | Sequence[str] | None = None  # pragma: allowlist secret
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the initial reports table."""
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
    )


def downgrade() -> None:
    """Remove the reports table."""
    op.drop_table("reports")

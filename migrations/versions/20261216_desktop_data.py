"""Add desktop profiles, reports and parts catalog."""

from pathlib import Path

from alembic import op

revision = "20261216_desktop"
down_revision = "20261216_mvp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA desktop")
    op.execute(
        """CREATE TABLE desktop.cache (
            key TEXT PRIMARY KEY, saved DOUBLE PRECISION NOT NULL, payload JSONB NOT NULL
        )"""
    )
    op.execute(
        """CREATE TABLE desktop.reports (
            installation TEXT NOT NULL, id TEXT NOT NULL, started DOUBLE PRECISION NOT NULL,
            title TEXT NOT NULL, report JSONB NOT NULL, samples JSONB NOT NULL,
            PRIMARY KEY (installation, id)
        )"""
    )
    op.execute(
        "CREATE INDEX reports_history ON desktop.reports (installation, started DESC, id DESC)"
    )
    op.execute(
        """CREATE TABLE desktop.profiles (
            installation TEXT PRIMARY KEY, settings JSONB NOT NULL, hardware JSONB NOT NULL
        )"""
    )
    catalog = Path(__file__).resolve().parents[2] / "PCPulse/server/assets/katalog.sql"
    db = op.get_bind()
    previous_path = db.exec_driver_sql("SHOW search_path").scalar_one()
    db.exec_driver_sql("SET LOCAL search_path TO desktop")
    db.exec_driver_sql(
        catalog.read_text(encoding="utf-8"), execution_options={"no_parameters": True}
    )
    db.exec_driver_sql("SELECT set_config('search_path', %s, true)", (previous_path,))


def downgrade() -> None:
    for table in ("profiles", "reports", "cache", "parts"):
        op.execute(f"DROP TABLE desktop.{table}")
    op.execute("DROP SCHEMA desktop")

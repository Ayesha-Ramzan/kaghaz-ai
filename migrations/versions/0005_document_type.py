"""Every document has a type, chosen at upload.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Before this the type was written only when extraction succeeded, and the
    # only thing ever extracted was an electricity bill.
    op.execute("UPDATE documents SET type = 'electricity_bill' WHERE type IS NULL")
    # batch: SQLite cannot alter a column in place.
    with op.batch_alter_table("documents") as batch:
        batch.alter_column(
            "type", existing_type=sa.String(32), nullable=False, server_default="electricity_bill"
        )


def downgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.alter_column("type", existing_type=sa.String(32), nullable=True, server_default=None)

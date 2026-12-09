"""store the extracted fields"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.add_column(sa.Column("fields", sa.JSON(), nullable=True))
        # server_default so rows that already exist get a value.
        batch.add_column(
            sa.Column("skipped_pages", sa.Integer(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("documents") as batch:
        batch.drop_column("skipped_pages")
        batch.drop_column("fields")

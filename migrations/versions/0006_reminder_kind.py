"""Reminders have a kind (bill, rent, renewal).

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

# 0004 created its unique key without a name; this gives the reflected one a name
# so batch mode can drop it.
NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s_%(column_1_name)s"}
OLD = "uq_reminders_document_id_send_on"
NEW = "uq_reminders_schedule"


def upgrade() -> None:
    with op.batch_alter_table("reminders", naming_convention=NAMING) as batch:
        batch.add_column(sa.Column("kind", sa.String(16), nullable=False, server_default="bill"))
        batch.drop_constraint(OLD, type_="unique")
        batch.create_unique_constraint(NEW, ["document_id", "kind", "due_date", "send_on"])


def downgrade() -> None:
    # The old key cannot hold a rent and a renewal reminder on the same day.
    op.execute("DELETE FROM reminders WHERE kind != 'bill'")
    with op.batch_alter_table("reminders") as batch:
        batch.drop_constraint(NEW, type_="unique")
        batch.drop_column("kind")
        batch.create_unique_constraint(OLD, ["document_id", "send_on"])

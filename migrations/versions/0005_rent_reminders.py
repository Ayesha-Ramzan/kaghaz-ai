"""distinguish bill, rent and renewal schedules"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

CONVENTION = {"uq": "uq_%(table_name)s_%(column_0_name)s_%(column_1_name)s"}


def upgrade() -> None:
    old_unique = next(
        constraint for constraint in sa.inspect(op.get_bind()).get_unique_constraints("reminders")
        if constraint["column_names"] == ["document_id", "send_on"]
    )
    with op.batch_alter_table("reminders", naming_convention=CONVENTION) as batch:
        batch.add_column(sa.Column("kind", sa.String(16), nullable=False, server_default="bill"))
        batch.drop_constraint(old_unique["name"] or "uq_reminders_document_id_send_on", type_="unique")
        batch.create_unique_constraint("uq_reminders_schedule", ["document_id", "send_on", "kind", "due_date"])


def downgrade() -> None:
    op.execute("DELETE FROM reminders WHERE kind != 'bill'")
    with op.batch_alter_table("reminders", naming_convention=CONVENTION) as batch:
        batch.drop_constraint("uq_reminders_schedule", type_="unique")
        batch.drop_column("kind")
        batch.create_unique_constraint("uq_reminders_document_id_send_on", ["document_id", "send_on"])

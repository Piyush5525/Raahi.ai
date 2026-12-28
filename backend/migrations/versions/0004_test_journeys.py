"""test journeys without a patient, recorded with consent: times and GPS quality, no places

Revision: 0004, after 0003. Going back keeps the table if there is anything in it.
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    from v1.models import Base

    Base.metadata.tables["journeys"].create(op.get_bind(), checkfirst=True)


def downgrade():
    if op.get_bind().execute(sa.text("SELECT EXISTS (SELECT 1 FROM journeys)")).scalar():
        raise RuntimeError("there are recorded journeys in the table: it stays")
    op.drop_table("journeys")

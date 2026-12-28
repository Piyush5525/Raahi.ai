"""government data, beside our own records: datasets with their licence, and their features

Revision: 0003, after 0002. Going back keeps the tables if there is anything in them.
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TABLES = ("gov_datasets", "gov_features")


def upgrade():
    from v1.models import Base

    bind = op.get_bind()
    for name in TABLES:
        Base.metadata.tables[name].create(bind, checkfirst=True)


def downgrade():
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT EXISTS (SELECT 1 FROM gov_datasets)")).scalar():
        raise RuntimeError("there is government data in the tables: take it out of use with gov.py undo; the tables stay")
    for name in reversed(TABLES):
        op.drop_table(name)

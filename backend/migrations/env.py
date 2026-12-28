"""Changes to the V1 database. The address comes from backend/.env, so no password is in this folder."""
from alembic import context
from geoalchemy2 import alembic_helpers

from v1.db import engine
from v1.models import Base


def ours(item, name, kind, reflected, compare_to):
    """The PostGIS image brings many tables of its own: only ours are looked at."""
    if kind == "table" and reflected and name not in Base.metadata.tables:
        return False
    return alembic_helpers.include_object(item, name, kind, reflected, compare_to)


with engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, include_object=ours,
                      process_revision_directives=alembic_helpers.writer, render_item=alembic_helpers.render_item)
    with context.begin_transaction():
        context.run_migrations()

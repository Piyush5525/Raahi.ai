"""live operation: the transfers, people, ambulances and positions in the schema "ops"; boundaries and provider health

Revision: 0002, after 0001. Going back never throws a record away: the schema is only renamed.
"""
import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = (
    'CREATE TABLE IF NOT EXISTS ops.users (username TEXT PRIMARY KEY, role TEXT NOT NULL, salt BYTEA NOT NULL, hash BYTEA NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.tokens (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.events (seq BIGSERIAL PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.audit (seq BIGSERIAL PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, role TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, reason TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.trips (id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL, ended TEXT)',
    'CREATE TABLE IF NOT EXISTS ops.trip_state (id TEXT PRIMARY KEY, saved_at DOUBLE PRECISION NOT NULL, data TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.track (trip_id TEXT NOT NULL, at TEXT NOT NULL, lat DOUBLE PRECISION NOT NULL, lon DOUBLE PRECISION NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_members (username TEXT PRIMARY KEY, org TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_hospitals (id TEXT PRIMARY KEY, data TEXT NOT NULL, rowid BIGSERIAL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_ambulances (id TEXT PRIMARY KEY, driver TEXT NOT NULL UNIQUE, data TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_cases (id TEXT PRIMARY KEY, status TEXT NOT NULL, created_by TEXT NOT NULL, request_id TEXT, sending TEXT NOT NULL, receiving TEXT NOT NULL, ambulance TEXT, driver TEXT, created_at TEXT NOT NULL, data TEXT NOT NULL)',
    "CREATE UNIQUE INDEX IF NOT EXISTS wf_one_job ON ops.wf_cases (ambulance) WHERE status='open' AND ambulance IS NOT NULL",
    'CREATE UNIQUE INDEX IF NOT EXISTS wf_one_request ON ops.wf_cases (created_by, request_id) WHERE request_id IS NOT NULL',
    'CREATE TABLE IF NOT EXISTS ops.wf_steps (seq BIGSERIAL PRIMARY KEY, case_id TEXT NOT NULL, attempt INTEGER NOT NULL, step TEXT NOT NULL, at TEXT NOT NULL, actor TEXT NOT NULL, UNIQUE (case_id, attempt, step))',
    'CREATE TABLE IF NOT EXISTS ops.wf_events (seq BIGSERIAL PRIMARY KEY, at TEXT NOT NULL, data TEXT NOT NULL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_inbox (who TEXT NOT NULL, seq BIGINT NOT NULL, PRIMARY KEY (who, seq))',
    'CREATE TABLE IF NOT EXISTS ops.wf_alerts (id TEXT PRIMARY KEY, case_id TEXT NOT NULL, open INTEGER NOT NULL, data TEXT NOT NULL, rowid BIGSERIAL)',
    'CREATE TABLE IF NOT EXISTS ops.wf_track (seq BIGSERIAL PRIMARY KEY, case_id TEXT NOT NULL, at TEXT NOT NULL, lat DOUBLE PRECISION NOT NULL, lon DOUBLE PRECISION NOT NULL, simulated INTEGER NOT NULL, phone_seq BIGINT, accuracy_m DOUBLE PRECISION, speed_kmh DOUBLE PRECISION, heading DOUBLE PRECISION, received_at TEXT)',
    'CREATE TABLE IF NOT EXISTS ops.wf_duty (driver TEXT PRIMARY KEY, sharing INTEGER NOT NULL, since TEXT NOT NULL, data TEXT)',
    'CREATE TABLE IF NOT EXISTS ops.wf_capacity (hospital TEXT PRIMARY KEY, data TEXT NOT NULL)',
    'CREATE INDEX IF NOT EXISTS wf_track_case ON ops.wf_track (case_id, seq)',
    'CREATE TABLE IF NOT EXISTS ops.wf_step_times (case_ref TEXT PRIMARY KEY, simulated INTEGER NOT NULL, data TEXT NOT NULL, rowid BIGSERIAL)',
)


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS ops")
    for sql in TABLES:
        op.execute(sql)
    op.add_column("hospital_entrances", sa.Column("restrictions", sa.Text(), nullable=True))
    op.add_column("hospital_entrances", sa.Column("emergency_access", sa.Boolean(), nullable=True))
    op.create_geospatial_table(
        "hospital_boundaries",
        sa.Column("hospital_id", sa.Text(), nullable=False),
        sa.Column("geometry", Geometry(geometry_type="POLYGON", srid=4326, dimension=2, spatial_index=False, from_text="ST_GeomFromEWKT", name="geometry", nullable=False), nullable=False),
        sa.Column("from_feature", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("verification_source", sa.Text(), nullable=False),
        sa.Column("verified_by", sa.Text(), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('verified', 'rejected')", name=op.f("ck_hospital_boundaries_status")),
        sa.CheckConstraint("ST_IsValid(geometry)", name=op.f("ck_hospital_boundaries_valid")),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.hospital_id"], name=op.f("fk_hospital_boundaries_hospital_id")),
        sa.ForeignKeyConstraint(["from_feature"], ["hospital_features.id"], name=op.f("fk_hospital_boundaries_from_feature")),
        sa.PrimaryKeyConstraint("hospital_id", name=op.f("pk_hospital_boundaries")))
    op.create_geospatial_index("idx_hospital_boundaries_geometry", "hospital_boundaries", ["geometry"], unique=False, postgresql_using="gist", postgresql_ops={})
    op.create_table(
        "provider_health",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("why", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_health")))
    op.create_index(op.f("ix_provider_health_provider_at"), "provider_health", ["provider", "at"], unique=False)


def downgrade():
    kept = "to_char(clock_timestamp(), 'YYYYMMDDHH24MISS')"
    op.execute(f"DO $$ BEGIN EXECUTE 'ALTER SCHEMA ops RENAME TO ops_kept_' || {kept}; END $$")
    op.execute(f"DO $$ BEGIN EXECUTE 'CREATE TABLE hospital_boundaries_kept_' || {kept} || ' AS TABLE hospital_boundaries'; END $$")
    op.drop_index(op.f("ix_provider_health_provider_at"), table_name="provider_health")
    op.drop_table("provider_health")
    op.drop_geospatial_index("idx_hospital_boundaries_geometry", table_name="hospital_boundaries", postgresql_using="gist", column_name="geometry")
    op.drop_geospatial_table("hospital_boundaries")
    op.drop_column("hospital_entrances", "emergency_access")
    op.drop_column("hospital_entrances", "restrictions")

"""The V1 tables in PostgreSQL with PostGIS. All places are WGS84 (SRID 4326), longitude first.

No patient names, phones or addresses anywhere: a transfer has a code and an age group. Nothing from TomTom or Google is
kept here, because their terms do not allow it; the CHECK rules below refuse those sources.
"""
from datetime import date, datetime

from geoalchemy2 import Geometry
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, MetaData, Text, UniqueConstraint, false, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SRID = 4326
FEATURE_KINDS = ("hospital_site", "hospital_building", "possible_enclosure", "candidate_entry_gate", "candidate_exit_gate", "nearby_gate",
                 "emergency_ward_entrance", "service_road_junction", "driveway_endpoint")
ACCESS_KINDS = ("entry_gate", "exit_gate", "emergency_dropoff", "approach_road")


def geom(kind="GEOMETRY", **more):
    return mapped_column(Geometry(kind, srid=SRID, spatial_index=True), **more)


def one_of(column, values, name):
    return CheckConstraint(f"{column} IN ({', '.join(repr(v) for v in values)})", name=name)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={"ix": "ix_%(table_name)s_%(column_0_N_name)s", "uq": "uq_%(table_name)s_%(column_0_N_name)s",
                                           "ck": "ck_%(table_name)s_%(constraint_name)s", "fk": "fk_%(table_name)s_%(column_0_name)s", "pk": "pk_%(table_name)s"})
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True), date: Date, dict: JSONB}


Now = lambda: mapped_column(server_default=func.now())
No = lambda: mapped_column(server_default=false())


class Hospital(Base):
    """campus is only where the campus is. It is never an entrance; see HospitalAccess for those."""
    __tablename__ = "hospitals"
    hospital_id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    address: Mapped[str | None]
    campus: Mapped[object] = geom("POINT", nullable=False)
    contact_phone: Mapped[str | None]
    contact_type: Mapped[str | None]
    emergency_phone: Mapped[str | None]
    published_service: Mapped[str | None]
    contact_url: Mapped[str | None]
    service_url: Mapped[str | None]
    campus_source_url: Mapped[str | None]
    extra_source_url: Mapped[str | None]
    reviewed_on: Mapped[date | None]
    gate_status: Mapped[str] = mapped_column(server_default="unverified")
    routing_enabled: Mapped[bool] = No()
    access_notes: Mapped[str | None]
    bed_availability: Mapped[str] = mapped_column(server_default="unknown")
    transfer_acceptance: Mapped[str] = mapped_column(server_default="unknown")
    source_file: Mapped[str | None]
    imported_at: Mapped[datetime] = Now()


class HospitalFeature(Base):
    """What OpenStreetMap shows at a hospital, for review only. The two CHECK rules keep it out of routing for good."""
    __tablename__ = "hospital_features"
    __table_args__ = (UniqueConstraint("hospital_id", "source", "kind"), one_of("kind", FEATURE_KINDS, "kind"),
                      CheckConstraint("NOT routing_enabled", name="never_routed"), CheckConstraint("NOT ambulance_access_verified", name="never_verified"),
                      CheckConstraint("ST_IsValid(geometry)", name="valid"))
    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[str] = mapped_column(ForeignKey("hospitals.hospital_id"))
    kind: Mapped[str]
    original_type: Mapped[str]
    geometry: Mapped[object] = geom(nullable=False)
    source: Mapped[str]
    road_source: Mapped[str | None]
    reviewed_on: Mapped[date | None]
    notes: Mapped[str | None]
    routing_enabled: Mapped[bool] = No()
    ambulance_access_verified: Mapped[bool] = No()
    attribution: Mapped[str]
    imported_at: Mapped[datetime] = Now()


class HospitalAccess(Base):
    """Entry gate, exit gate, emergency drop-off and approach road, each on its own row: only what a person entered."""
    __tablename__ = "hospital_entrances"
    __table_args__ = (UniqueConstraint("hospital_id", "kind"), one_of("kind", ACCESS_KINDS, "kind"), one_of("status", ("unverified", "verified", "rejected"), "status"),
                      CheckConstraint("status <> 'verified' OR (verified_by IS NOT NULL AND verified_on IS NOT NULL AND verification_source IS NOT NULL)", name="who_verified"),
                      CheckConstraint("kind = 'approach_road' OR status = 'rejected' OR location IS NOT NULL", name="has_place"))
    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[str] = mapped_column(ForeignKey("hospitals.hospital_id"))
    kind: Mapped[str]
    location: Mapped[object | None] = geom("POINT")
    label: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="unverified")
    from_feature: Mapped[int | None] = mapped_column(ForeignKey("hospital_features.id"))
    verification_source: Mapped[str | None]
    verified_by: Mapped[str | None]
    verified_on: Mapped[date | None]
    notes: Mapped[str | None]
    restrictions: Mapped[str | None]  # what the person who checked it saw: one-way, height bar, hours
    emergency_access: Mapped[bool | None]  # does it lead to the emergency department? None: nobody has said
    version: Mapped[int] = mapped_column(server_default="1")
    updated_at: Mapped[datetime] = Now()


class HospitalBoundary(Base):
    """The edge of a hospital's grounds, once an operator has checked a mapped one. Used only to ask the driver "are you there?"."""
    __tablename__ = "hospital_boundaries"
    __table_args__ = (one_of("status", ("verified", "rejected"), "status"), CheckConstraint("ST_IsValid(geometry)", name="valid"))
    hospital_id: Mapped[str] = mapped_column(ForeignKey("hospitals.hospital_id"), primary_key=True)
    geometry: Mapped[object] = geom("POLYGON", nullable=False)
    from_feature: Mapped[int] = mapped_column(ForeignKey("hospital_features.id"))
    status: Mapped[str]
    verification_source: Mapped[str]
    verified_by: Mapped[str]
    verified_on: Mapped[date]
    notes: Mapped[str | None]
    version: Mapped[int] = mapped_column(server_default="1")
    updated_at: Mapped[datetime] = Now()


class ProviderHealth(Base):
    """When an outside service began to work or stopped: one row for each change, never what the service said."""
    __tablename__ = "provider_health"
    __table_args__ = (Index(None, "provider", "at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = Now()
    provider: Mapped[str]
    state: Mapped[str]
    why: Mapped[str | None]


class Journey(Base):
    """A test drive without a patient, recorded with consent: times and how good the GPS was. No place, no hospital, and no time of a provider whose
    terms do not allow it (see config/gurugram.yaml, journeys)."""
    __tablename__ = "journeys"
    __table_args__ = (one_of("state", ("started", "finished", "abandoned"), "state"), Index(None, "username", "started_at"),
                      CheckConstraint("NOT (jsonb_exists(etas, 'google') OR jsonb_exists(etas, 'mapbox'))", name="allowed"))
    id: Mapped[str] = mapped_column(primary_key=True)
    username: Mapped[str]
    consented_at: Mapped[datetime]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    state: Mapped[str]
    etas: Mapped[dict]
    elapsed_s: Mapped[int | None]
    reached: Mapped[bool] = No()
    fixes: Mapped[int | None]
    accuracy_mean_m: Mapped[float | None]
    accuracy_worst_m: Mapped[float | None]
    gaps: Mapped[int | None]
    gap_longest_s: Mapped[int | None]
    gap_total_s: Mapped[int | None]
    deviation_max_m: Mapped[float | None]


class GovDataset(Base):
    """One file or layer of a public body, with its licence or permission, its age, and whether it is in use. Kept apart from our own records."""
    __tablename__ = "gov_datasets"
    __table_args__ = (one_of("kind", ("roads", "road_condition", "hospitals", "boundary"), "kind"), one_of("status", ("active", "withdrawn"), "status"), one_of("verification", ("unverified", "verified", "rejected"), "verification"),
                      CheckConstraint("permission_ref IS NOT NULL OR (licence IS NOT NULL AND licence_url IS NOT NULL)", name="allowed"),
                      Index("uq_gov_datasets_in_use", "sha256", unique=True, postgresql_where=text("status = 'active'")))
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    publisher: Mapped[str]
    kind: Mapped[str]
    source_url: Mapped[str]
    licence: Mapped[str | None]
    licence_url: Mapped[str | None]
    permission_ref: Mapped[str | None]
    attribution: Mapped[str]
    observed_on: Mapped[date]
    imported_at: Mapped[datetime] = Now()
    imported_by: Mapped[str]
    file_name: Mapped[str | None]
    sha256: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="active")
    verification: Mapped[str] = mapped_column(server_default="unverified")
    withdrawn_at: Mapped[datetime | None]
    withdrawn_why: Mapped[str | None]
    report: Mapped[dict] = mapped_column(server_default=text("'{}'::jsonb"))


class GovFeature(Base):
    """One record of such a dataset, in the words of its source. The CHECK keeps it out of routing for good: a survey is not a closure."""
    __tablename__ = "gov_features"
    __table_args__ = (UniqueConstraint("dataset_id", "digest"), CheckConstraint("NOT changes_routes", name="never_routed"), CheckConstraint("ST_IsValid(geometry)", name="valid"))
    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("gov_datasets.id"))
    digest: Mapped[str]
    geometry: Mapped[object] = geom(nullable=False)
    properties: Mapped[dict]
    said: Mapped[dict]  # owner, surface, condition, construction, maintenance, access, diversion, structure, closure, valid_until
    observed_on: Mapped[date]
    match_share: Mapped[float | None]
    osm_ways: Mapped[list | None] = mapped_column(JSONB)
    changes_routes: Mapped[bool] = No()


class Ambulance(Base):
    __tablename__ = "ambulances"
    ambulance_id: Mapped[str] = mapped_column(primary_key=True)
    kind: Mapped[str]
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    simulated: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = Now()


class Transfer(Base):
    __tablename__ = "transfers"
    __table_args__ = (CheckConstraint("sending_id <> receiving_id", name="two_hospitals"), Index(None, "status", "created_at"))
    transfer_id: Mapped[str] = mapped_column(primary_key=True)
    patient_code: Mapped[str]
    age_group: Mapped[str | None]
    priority: Mapped[str | None]
    status: Mapped[str]
    sending_id: Mapped[str] = mapped_column(ForeignKey("hospitals.hospital_id"))
    receiving_id: Mapped[str] = mapped_column(ForeignKey("hospitals.hospital_id"))
    ambulance_id: Mapped[str | None] = mapped_column(ForeignKey("ambulances.ambulance_id"))
    simulated: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = Now()
    updated_at: Mapped[datetime] = Now()


class AmbulancePosition(Base):
    __tablename__ = "ambulance_positions"
    __table_args__ = (UniqueConstraint("ambulance_id", "recorded_at"),)  # the same GPS point twice is one point
    id: Mapped[int] = mapped_column(primary_key=True)
    ambulance_id: Mapped[str] = mapped_column(ForeignKey("ambulances.ambulance_id"))
    transfer_id: Mapped[str | None] = mapped_column(ForeignKey("transfers.transfer_id"), index=True)
    location: Mapped[object] = geom("POINT", nullable=False)
    recorded_at: Mapped[datetime]
    received_at: Mapped[datetime] = Now()
    speed_kmh: Mapped[float | None]
    heading: Mapped[float | None]
    accuracy_m: Mapped[float | None]
    simulated: Mapped[bool]


class Incident(Base):
    """Our own incidents. What TomTom says is shown as it comes and never stored here."""
    __tablename__ = "incidents"
    __table_args__ = (one_of("source", ("citizen", "operator", "authority", "simulated"), "source"), Index(None, "status", "last_seen_at"),
                      one_of("status", ("unverified", "verified", "rejected", "resolved", "expired"), "status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="unverified")
    source: Mapped[str]
    geometry: Mapped[object] = geom(nullable=False)
    description: Mapped[str | None]
    started_at: Mapped[datetime | None]
    last_seen_at: Mapped[datetime] = Now()
    ended_at: Mapped[datetime | None]


class IncidentReport(Base):
    __tablename__ = "incident_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    reporter: Mapped[str]  # an account name, never a person's name or phone
    kind: Mapped[str]
    description: Mapped[str | None]
    location: Mapped[object] = geom("POINT", nullable=False)
    observed_at: Mapped[datetime]
    received_at: Mapped[datetime] = Now()


class IncidentVerification(Base):
    __tablename__ = "incident_verifications"
    __table_args__ = (one_of("decision", ("verified", "rejected", "needs_evidence", "resolved"), "decision"), one_of("role", ("operator", "authority"), "role"))
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"), index=True)
    actor: Mapped[str]
    role: Mapped[str]
    decision: Mapped[str]
    reason: Mapped[str]
    at: Mapped[datetime] = Now()


class RoadClosure(Base):
    """Only closures that an operator or authority confirmed: verified_by cannot be empty."""
    __tablename__ = "road_closures"
    __table_args__ = (one_of("extent", ("full", "partial"), "extent"), CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="ends_later"))
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), index=True)
    geometry: Mapped[object] = geom(nullable=False)
    extent: Mapped[str]
    reason: Mapped[str]
    verified_by: Mapped[str]
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime | None]
    lifted_at: Mapped[datetime | None]


class RouteHistory(Base):
    """Only routes worked out on OpenStreetMap. Google's and TomTom's may not be kept."""
    __tablename__ = "route_history"
    __table_args__ = (one_of("provider", ("osrm", "own"), "only_osm"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    transfer_id: Mapped[str | None] = mapped_column(ForeignKey("transfers.transfer_id"), index=True)
    provider: Mapped[str]
    geometry: Mapped[object] = geom("LINESTRING", nullable=False)
    distance_m: Mapped[float]
    duration_s: Mapped[float]
    computed_at: Mapped[datetime] = Now()


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index(None, "recipient", "created_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str]
    transfer_id: Mapped[str | None] = mapped_column(ForeignKey("transfers.transfer_id"))
    kind: Mapped[str]
    body: Mapped[str]
    urgent: Mapped[bool] = No()
    created_at: Mapped[datetime] = Now()
    read_at: Mapped[datetime | None]


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index(None, "target_type", "target_id", "at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = Now()
    actor: Mapped[str]
    role: Mapped[str]
    action: Mapped[str]
    target_type: Mapped[str]
    target_id: Mapped[str]
    detail: Mapped[dict] = mapped_column(server_default=text("'{}'::jsonb"))

"""System 5: typed report records and the checks a report must pass. Rules only, standard library.

received_at is stamped by whoever takes the report in; observed_at is what the source says.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum


class SourceType(StrEnum):
    APP_USER = "app_user"
    OPERATOR = "operator"
    AUTHORITY = "authority"
    TRAFFIC_FEED = "traffic_feed"
    CAMERA = "camera"


class Kind(StrEnum):
    ACCIDENT = "accident"
    BREAKDOWN = "breakdown"
    BLOCKAGE = "blockage"
    CONGESTION = "congestion"
    SIGNAL_FAULT = "signal_fault"
    OTHER = "other"


class Passability(StrEnum):
    OPEN = "open"
    PARTIAL = "partial"
    CLOSED = "closed"
    UNSURE = "unsure"


class Direction(StrEnum):
    N = "N"
    NE = "NE"
    E = "E"
    SE = "SE"
    S = "S"
    SW = "SW"
    W = "W"
    NW = "NW"
    UNKNOWN = "unknown"


class VehicleClass(StrEnum):
    ALL = "all"
    HEAVY = "heavy"
    CAR = "car"
    TWO_WHEELER = "two_wheeler"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Report:
    report_id: str
    source_type: SourceType
    source_id: str
    observed_at: datetime
    received_at: datetime
    lat: float
    lon: float
    type: Kind
    passability: Passability
    direction: Direction = Direction.UNKNOWN
    vehicle_class: VehicleClass = VehicleClass.UNKNOWN
    road_id: str | None = None
    note: str = ""
    corrects: str | None = None  # report_id this one replaces; same source only


class Rejected(ValueError):
    """Bad data; the message says what is wrong."""


def utc(value, field):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            raise Rejected(f"{field} is not an ISO date and time: {value!r}") from None
    if not isinstance(value, datetime) or value.utcoffset() != timedelta(0):
        raise Rejected(f"{field} must be a date and time in UTC")
    return value


def choice(enum, value, field):
    try:
        return enum(value)
    except ValueError:
        raise Rejected(f"unknown {field}: {value!r} (use {', '.join(enum)})") from None


def text(data, field):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Rejected(f"missing {field}")
    return value.strip()


def coordinate(data, field, limit, name):
    value = data.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > limit:
        raise Rejected(f"bad {name}: {value!r}")
    return float(value)


def parse(data, config):
    """A dict of raw fields -> Report, or Rejected with the reason."""
    received = utc(data.get("received_at"), "received_at")
    observed = utc(data.get("observed_at"), "observed_at")
    if observed > received + timedelta(seconds=config["max_future_s"]):
        raise Rejected("observed_at is in the future")
    if observed < received - timedelta(hours=config["max_age_h"]):
        raise Rejected(f"observation is too old (over {config['max_age_h']} h)")
    lat, lon = coordinate(data, "lat", 90, "latitude"), coordinate(data, "lon", 180, "longitude")
    (south, north), (west, east) = config["area"]["lat"], config["area"]["lon"]
    if not (south <= lat <= north and west <= lon <= east):
        raise Rejected(f"location {lat}, {lon} is outside the service area")
    return Report(
        report_id=text(data, "report_id"),
        source_type=choice(SourceType, data.get("source_type"), "source_type"),
        source_id=text(data, "source_id"),
        observed_at=observed, received_at=received, lat=lat, lon=lon,
        type=choice(Kind, data.get("type"), "type"),
        passability=choice(Passability, data.get("passability"), "passability"),
        direction=choice(Direction, data.get("direction") or "unknown", "direction"),
        vehicle_class=choice(VehicleClass, data.get("vehicle_class") or "unknown", "vehicle_class"),
        road_id=data.get("road_id") or None,
        note=str(data.get("note") or ""),
        corrects=data.get("corrects") or None,
    )

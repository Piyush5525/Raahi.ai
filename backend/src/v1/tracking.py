"""Where the ambulances are: the last place in the cache for quick answers, every place in the database for the trip."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from v1.models import AmbulancePosition as Position

KEEP_LAST_S = 600
FUTURE = timedelta(seconds=30)


class Tracker:
    def __init__(self, session, cache, clock=lambda: datetime.now(timezone.utc)):
        self.session, self.cache, self.clock = session, cache, clock

    def record(self, ambulance_id, lat, lon, recorded_at, simulated, **more):
        """False if this point was there already. Points from the future or without a time zone are refused."""
        if recorded_at.tzinfo is None or recorded_at > self.clock() + FUTURE or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("wrong time or place")
        with self.session() as s, s.begin():
            new = s.execute(insert(Position).values(ambulance_id=ambulance_id, location=f"SRID=4326;POINT({lon} {lat})", recorded_at=recorded_at,
                                                    simulated=simulated, **more).on_conflict_do_nothing().returning(Position.id)).first()
        last = self.cache.get(f"v1:last:{ambulance_id}")
        if new and (not last or datetime.fromisoformat(last["recorded_at"]) < recorded_at):  # an old point that comes late is not the last place
            self.cache.put(f"v1:last:{ambulance_id}", {"lat": lat, "lon": lon, "recorded_at": recorded_at.isoformat(), "simulated": simulated}, KEEP_LAST_S)
        return bool(new)

    def last(self, ambulance_id):
        """The last place with its age in seconds, or None."""
        found = self.cache.get(f"v1:last:{ambulance_id}")
        if not found:
            with self.session() as s:
                row = s.execute(select(func.ST_Y(Position.location), func.ST_X(Position.location), Position.recorded_at, Position.simulated)
                                .where(Position.ambulance_id == ambulance_id).order_by(Position.recorded_at.desc()).limit(1)).first()
            if not row:
                return None
            found = {"lat": row[0], "lon": row[1], "recorded_at": row[2].isoformat(), "simulated": row[3]}
        return {**found, "age_s": round((self.clock() - datetime.fromisoformat(found["recorded_at"])).total_seconds())}

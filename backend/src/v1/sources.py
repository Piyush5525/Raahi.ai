"""What we ask from outside and what came of it: the state of each provider, and where reports of incidents can come from."""
import threading
from datetime import datetime, timezone

from sqlalchemy import text

GAP_S = 300  # a check by hand costs a real request: not more often than this for one provider
TWO = ((28.43853, 77.04025), (28.4572, 77.0728))  # H001 to H002

ABOUT = {
    "google_maps": {"name": "Google Maps (map, traffic layer)", "use": "the Google map and its own traffic layer, in your browser", "traffic": "live, coloured by Google; Google gives no time of observation",
                    "limits": "Prototype viewing only. Google's terms exclude emergency response. Its content stays on the Google map.", "attribution": "Google"},
    "google": {"name": "Google Routes", "use": "routes on the Google map", "traffic": "the travel time counts live traffic", "limits": "Shown on the Google map only, never stored. Not for emergency response.", "attribution": "Google"},
    "mapbox": {"name": "Mapbox (map, traffic, directions)", "use": "the Mapbox map, its traffic colours, and routes on it", "traffic": "live or typical, as Mapbox estimates it; many roads are unknown",
               "limits": "Shown on the Mapbox map only, never stored.", "attribution": "© Mapbox © OpenStreetMap"},
    "mappls": {"name": "Mappls (MapmyIndia)", "use": "time with and without traffic for the same route; distance of a GPS point from the road", "traffic": "in the travel time only",
               "limits": "Asked by this server only. Numbers, no lines. route_traffic is not part of this account.", "attribution": "Mappls MapmyIndia"},
    "tomtom": {"name": "TomTom", "use": "nothing now", "traffic": "not shown", "limits": "Its terms need a written agreement for ambulance use.", "attribution": "TomTom"},
    "cesium": {"name": "Cesium ion", "use": "ground and buildings of the 3D map", "traffic": "none", "limits": "Free plan: not for commercial use.", "attribution": "Cesium ion"},
    "own": {"name": "RAAHI's own route engine", "use": "routes on the OpenStreetMap and 3D maps, and the arrival estimates of transfers", "traffic": "none: assumed speeds by kind of road",
            "limits": "Not checked for ambulances.", "attribution": "© OpenStreetMap contributors"}}


class Health:
    """The last thing each provider said. A change of state is kept in the database, so that it is known after a restart too."""

    def __init__(self, database):
        self.database, self.lock, self.last, self.checked, self.read = database, threading.Lock(), {}, {}, False

    def told(self, answer):
        """Our own limits are ours, not the provider's state."""
        if answer.state in ("switched_off", "unconfigured", "not_permitted") or answer.state == "busy" and "our own" in answer.why:
            return
        state = "working" if answer.state in ("ok", "nothing") else answer.state
        self._start()
        with self.lock:
            before, self.last[answer.provider] = self.last.get(answer.provider), {"state": state, "why": answer.why, "at": answer.asked_at.isoformat()}
        if not before or before["state"] != state:
            try:
                with self.database() as s:
                    s.execute(text("INSERT INTO provider_health (provider, state, why) VALUES (:p, :s, :w)"), {"p": answer.provider, "s": state, "w": answer.why or None})
            except Exception as error:  # the record is lost, the work goes on
                print(f"provider health: {type(error).__name__}", flush=True)

    def _start(self):
        with self.lock:
            if self.read:
                return
            self.read = True
        try:
            with self.database() as s:
                rows = s.execute(text("SELECT DISTINCT ON (provider) provider, state, why, at FROM provider_health ORDER BY provider, at DESC")).all()
        except Exception:
            return
        with self.lock:
            for r in rows:
                self.last.setdefault(r.provider, {"state": r.state, "why": r.why or "", "at": r.at.isoformat()})

    def of(self, provider):
        self._start()
        return self.last.get(provider)

    def may_check(self, provider):
        now = datetime.now(timezone.utc).timestamp()
        with self.lock:
            if now - self.checked.get(provider, 0) < GAP_S:
                return False
            self.checked[provider] = now
            return True


def listing(hub):
    """Every provider: is there a key, what did it say last, how much was asked today."""
    keys = {"google_maps": hub.config.google_browser_key, "google": hub.config.google_key, "mapbox": hub.config.mapbox_token, "mappls": hub.config.mappls_key,
            "tomtom": hub.config.tomtom_key, "cesium": hub.config.cesium_token}
    out = []
    for name, about in ABOUT.items():
        row = {"id": name, **about, "configured": name == "own" or bool(keys[name]), "last": hub.health.of(name), "used_today": None, "per_day": None, "can_check": name in CHECKS and bool(keys[name]) and not hub.off(name)}
        if name in ("google", "mapbox", "mappls"):
            web = getattr(hub, f"{name}_web")
            row.update(used_today=web.limit.used(), per_day=web.limit.per_day)
        row["state"] = ("working" if name == "own" else "not permitted" if name == "tomtom" else "switched off" if hub.off(name) else "no key" if not row["configured"]
                        else row["last"]["state"] if row["last"] else "not asked yet")
        out.append(row)
    return out


CHECKS = {"google": lambda hub: hub.google.routes(TWO), "mapbox": lambda hub: hub.mapbox.plan(*TWO), "mappls": lambda hub: hub.mappls.compare(*TWO)}


def incident_sources(hub):
    """Every possible source of incidents, and honestly what it gives."""
    mapbox = hub.health.of("mapbox") or {}
    return [
        {"id": "operator", "name": "Reports made in RAAHI", "state": "working", "kind": "own", "why": "made by drivers and staff, checked by an operator"},
        {"id": "mapbox", "name": "Mapbox", "state": "switched off" if hub.off("mapbox") else "along a route only" if hub.config.mapbox_token else "no key", "kind": "third_party", "last": mapbox.get("state"),
         "why": "Mapbox names incidents only on a way that was asked for. It has no list for the city."},
        {"id": "mappls", "name": "Mappls", "state": "not in this account", "kind": "third_party", "why": "none of the services of this account gives incidents or closures"},
        {"id": "tomtom", "name": "TomTom", "state": "not permitted", "kind": "third_party", "why": "its terms need a written agreement for ambulance use"},
        {"id": "official", "name": "Gurugram traffic police", "state": "no feed", "kind": "official", "why": "no public data feed was found; by telephone: 1095"}]

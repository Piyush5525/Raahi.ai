"""What works right now. Prints states and numbers, never a key.

    python backend/src/v1/verify.py --local     # database, cache, road router
    python backend/src/v1/verify.py             # also TomTom, Google and Cesium, each only if it is approved; none in zero-cost mode
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx

from v1.api import Hub, secret
from v1.roads import CFG


def main():
    hub = Hub()
    for name, found in hub.status().items():
        print(f"{name:9} {found['state']}" + (f"  ({found.get('postgis') or found.get('why')})" if found.get("postgis") or found.get("why") else ""))
    if "--local" in sys.argv:
        return
    print("\nTomTom Traffic Flow, speeds in km/h")
    for p in CFG["tomtom"]["coverage_points"]:
        a = hub.traffic.flow(p["lat"], p["lon"])
        d = a.data or {}
        print(f"  {p['name']:30} {a.state:12} " + (f"now {d['current_kmh']}, calm {d['free_flow_kmh']}, slower by {d['congestion']:.0%}, delay {d['delay_s']} s, confidence {d['confidence']}, closed {d['road_closed']}" if a.ok else a.why))
    a = hub.incidents.incidents(CFG["bbox"])
    if a.ok:
        found = a.data["incidents"]
        has = lambda k: sum(i[k] not in (None, "") for i in found)
        print(f"TomTom Incident Details: {len(found)} in the Gurugram box: {dict(Counter(i['kind'] for i in found))}")
        print(f"  with coordinates {has('geometry')}, start time {has('started_at')}, end time {has('ends_at')}, delay {has('delay_s')}, last report time {has('last_reported_at')}")
        print(f"  {a.data['note']}")
    else:
        print("TomTom Incident Details:", a.state, a.why)
    a = hub.google.routes([(28.4595, 77.0266), (28.4390, 77.0405)])
    print("Google Routes:", a.state, f"{a.data[0].distance_m} m, {a.data[0].duration_s:.0f} s with traffic" if a.ok else a.why)
    for name, asset in (("World Terrain", 1), ("OSM Buildings", 96188)):
        if hub.off("cesium"):
            print(f"Cesium {name}: {hub.off('cesium')}")
            continue
        try:
            reply = httpx.get(f"https://api.cesium.com/v1/assets/{asset}/endpoint", headers={"Authorization": f"Bearer {secret(hub.config.cesium_token)}"}, timeout=15)
            print(f"Cesium {name}:", "ok" if reply.status_code == 200 else f"refused ({reply.status_code})")
        except httpx.HTTPError as error:
            print(f"Cesium {name}: no answer ({type(error).__name__})")


if __name__ == "__main__":
    main()

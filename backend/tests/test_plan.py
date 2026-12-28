"""Ways from the providers and what is said about them. The replies here are MADE UP, in the shape that Google, Mapbox and Mappls gave on 28 December
2026; nothing is asked from outside. What the providers really answer is checked by scripts/check_providers.py."""
import json
from types import SimpleNamespace

import httpx
import pytest

from api_service import Refused
from v1 import plan as P
from v1.providers import Answer
from v1.providers.google import GoogleRoutes, decode
from v1.providers.mapbox import MapboxRoutes
from v1.providers.mappls import Mappls
from v1.providers.web import Limit, Web

A, B = (28.4385, 77.0403), (28.4572, 77.0728)


def web(reply, key="made-up-key"):
    asked = []

    def answer(request):
        asked.append(request)
        return reply(request) if callable(reply) else reply
    return Web("test", key, Limit("test", 100, 1000), None, httpx.MockTransport(answer)), asked


def way(seconds, metres=6000, calm=600, path=None, **more):
    return {"by": [], "metres": metres, "seconds": seconds, "calm_seconds": calm, "path": path or [[28.44, 77.04], [28.45, 77.04]], "warnings": [], "traffic": [], "unknown_share": 0.0,
            "jam_share": 0.0, "incidents": [], "blocked_by": [], "blocked_sure": True, "doubtful": [], "delay_s": seconds - (calm or 0), **more}


EAST, WEST = [[28.44, 77.04], [28.45, 77.04]], [[28.44, 77.08], [28.45, 77.08]]
kinds = lambda advice: [a["kind"] for a in advice]


# ---- reading the replies ------------------------------------------------------------------

def test_googles_line_is_read():
    assert decode("_p~iF~ps|U_ulLnnqC_mqNvxq`@") == [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]  # the example in Google's own documentation


def test_google_gives_time_with_and_without_traffic():
    w, asked = web(httpx.Response(200, json={"routes": [{"distanceMeters": 6083, "duration": "1201s", "staticDuration": "1134s", "description": "NH 48", "warnings": ["Private roads."],
                                                         "polyline": {"encodedPolyline": "_p~iF~ps|U_ulLnnqC"}}]}))
    r = GoogleRoutes(w).plan(A, B).data[0]
    assert (r["metres"], r["seconds"], r["calm_seconds"], r["by"], r["unknown_share"]) == (6083, 1201, 1134, ["NH 48"], None)
    assert json.loads(asked[0].content)["routingPreference"] == "TRAFFIC_AWARE" and "made-up-key" not in str(asked[0].url)


def mapbox_route(**leg):
    return {"distance": 300.0, "duration": 90.0, "duration_typical": 60.0, "geometry": {"coordinates": [[77.04, 28.44], [77.04, 28.441], [77.04, 28.442], [77.04, 28.443]]},
            "legs": [{"summary": "Sohna Road, NH48", "annotation": {"congestion": ["low", "unknown", "severe"], "distance": [100, 100, 100], "maxspeed": [{"speed": 50, "unit": "km/h"}, {"unknown": True}, {"unknown": True}]}, **leg}]}


def test_mapbox_keeps_unknown_unknown():
    w, asked = web(httpx.Response(200, json={"routes": [mapbox_route()]}))
    r = MapboxRoutes(w).plan(A, B).data[0]
    assert [t["level"] for t in r["traffic"]] == ["low", "unknown", "severe"] and r["traffic"][1] == {"from": 1, "to": 2, "level": "unknown"}
    assert (r["unknown_share"], r["jam_share"], r["limits_known_share"], r["by"]) == (0.333, 0.333, 0.333, ["Sohna Road", "NH48"]) and r["path"][0] == [28.44, 77.04]


def test_mapbox_without_any_traffic_is_all_unknown():
    r = MapboxRoutes(web(httpx.Response(200, json={"routes": [mapbox_route(annotation={})]}))[0]).plan(A, B).data[0]
    assert r["unknown_share"] == 1.0 and r["limits_known_share"] is None


def test_mapbox_closures_and_incidents_are_said_to_be_mapboxs():
    leg = {"closures": [{"geometry_index_start": 1, "geometry_index_end": 2}], "incidents": [{"id": "7", "type": "accident", "impact": "major", "closed": False, "description": "Crash", "geometry_index_start": 0, "geometry_index_end": 1}]}
    r = MapboxRoutes(web(httpx.Response(200, json={"routes": [mapbox_route(**leg)]}))[0]).plan(A, B).data[0]
    assert r["traffic"][1]["level"] == "closed"
    i = r["incidents"][0]
    assert (i["id"], i["source"], i["category"], i["closed"], i["verified_by_us"], len(i["geometry"])) == ("mapbox:7", "Mapbox", "accident", False, False, 2)


@pytest.mark.parametrize("reply", [httpx.Response(200, json={}), httpx.Response(200, json={"routes": [{}]}), httpx.Response(200, text="x"), httpx.Response(401), httpx.Response(429), httpx.Response(500),
                                   lambda r: (_ for _ in ()).throw(httpx.ConnectError(f"no way to {r.url}"))])
@pytest.mark.parametrize("ask", [lambda w: GoogleRoutes(w).plan(A, B), lambda w: MapboxRoutes(w).plan(A, B), lambda w: Mappls(w).matrix([A, B]), lambda w: Mappls(w).from_road([A, B])])
def test_a_failing_provider_gives_no_way_and_no_key(ask, reply):
    a = ask(web(reply)[0])
    assert not a.ok and "made-up-key" not in str(a)


def test_mappls_gives_a_delay_only_for_the_same_way():
    def reply(eta, metres):
        return lambda r: httpx.Response(200, json={"routes": [{"distance": metres if "route_eta" in str(r.url) else 6067.5, "duration": eta if "route_eta" in str(r.url) else 713.1}]})
    same = Mappls(web(reply(996.2, 6067.5))[0]).compare(A, B)
    assert (same["calm"]["seconds"], same["traffic"]["seconds"], same["delay_s"], same["comparable"]) == (713, 996, 283, True)
    other = Mappls(web(reply(900, 8000))[0]).compare(A, B)
    assert other["delay_s"] is None and not other["comparable"] and "different ways" in other["note"]
    no = Mappls(web(httpx.Response(401))[0]).compare(A, B)
    assert no["delay_s"] is None and no["traffic"] is None and "console" in no["traffic_why"]


def test_mappls_gets_places_only():
    w, asked = web(httpx.Response(200, json={"results": {"snappedPoints": [{"distance": 1.3}, {"distance": 48.94}]}}))
    assert Mappls(w).from_road([A, B]).data == {"away_m": 48.9}
    assert set(asked[0].url.params) == {"access_token", "pts"}
    assert Mappls(w).from_road([A]).state == "nothing" and len(asked) == 1  # one place is not enough, so nothing is asked


# ---- is a marked road on the way? -----------------------------------------------------------

@pytest.mark.parametrize("line, on", [
    ([[28.444, 77.04], [28.446, 77.04]], True), ([[28.446, 77.04], [28.444, 77.04]], False),  # the other direction of the same road
    ([[28.445, 77.039], [28.445, 77.041]], False),  # a road that only crosses
    ([[28.444, 77.0403], [28.446, 77.0403]], False), ([[28.444, 77.0401], [28.446, 77.0401]], True)])  # 29 m beside, 10 m beside
def test_a_closed_road_counts_only_in_its_own_direction(line, on):
    assert P.runs_along(EAST, line) is on


def test_the_same_way_is_known_again():
    assert P.same_way(EAST, [[28.44, 77.0401], [28.445, 77.0401], [28.45, 77.0401]]) and not P.same_way(EAST, WEST)


# ---- what is said ----------------------------------------------------------------------------

def test_ways_are_listed_by_time_and_the_shortest_is_marked():
    routes, at, advice = P.advise([way(900, 5000), way(700, 7000), way(800, 6000)], 60, "Mapbox")
    assert [r["seconds"] for r in routes] == [700, 800, 900] and [r["shortest"] for r in routes] == [False, False, True] and at == 0 and advice == []


def test_a_small_accident_is_said_and_the_way_stays():
    crash = {"closed": False, "description": "Crash on the left lane", "category": "accident"}
    routes, at, advice = P.advise([way(700, path=EAST, incidents=[crash]), way(690, path=WEST)], 60, "Mapbox", EAST)
    assert routes[at]["path"] == EAST and kinds(advice) == ["warn"] and "the road is open" in advice[0]["text"]


def test_a_closed_way_is_left_and_the_reason_is_given():
    routes, at, advice = P.advise([way(700, path=EAST, blocked_by=["MG Road"]), way(900, calm=880, path=WEST)], 60, "Google", EAST)
    assert routes[at]["path"] == WEST and kinds(advice) == ["blocked"] and "MG Road" in advice[0]["text"] and "operator verified" in advice[0]["text"]


def test_if_every_way_is_closed_none_is_offered():
    routes, at, advice = P.advise([way(700, blocked_by=["MG Road"]), way(900, path=WEST, blocked_by=["MG Road"], blocked_sure=False)], 60, "Google")
    assert advice[0]["kind"] == "no_route" and all(r["blocked_by"] for r in routes)


def test_heavy_traffic_names_a_better_way_but_a_person_chooses():
    routes, at, advice = P.advise([way(1200, path=EAST, jam_share=0.4), way(800, path=WEST)], 60, "Mapbox", EAST)
    assert routes[at]["path"] == EAST and advice[0]["kind"] == "faster" and routes[advice[0]["route"]]["path"] == WEST and "7 min" in advice[0]["text"]


@pytest.mark.parametrize("mine, other", [(1000, 960), (1000, 945), (3000, 2880), (1000, 1040)])
def test_two_like_ways_never_take_turns(mine, other):
    """Less than a minute or less than a twentieth is no reason to change, seen from either of the two."""
    for seen_from in (EAST, WEST):
        routes, at, advice = P.advise([way(mine, path=EAST), way(other, path=WEST)], 60, "Mapbox", seen_from)
        assert routes[at]["path"] == seen_from and not {"faster", "blocked"} & set(kinds(advice))


def test_missing_traffic_is_never_a_clear_road():
    for r in (way(700, unknown_share=0.7), way(700, calm=None, unknown_share=None)):
        advice = P.advise([r], 60, "Mapbox")[2]
        assert kinds(advice) == ["no_traffic"] and "does not mean that the road is clear" in advice[0]["text"]


def test_an_unconfirmed_report_never_moves_the_way():
    routes, at, advice = P.advise([way(700, path=EAST, doubtful=["Sohna Road"]), way(720, path=WEST)], 60, "Mapbox", EAST)
    assert routes[at]["path"] == EAST and kinds(advice) == ["verify"]


# ---- the whole plan ----------------------------------------------------------------------------

def plans(replies, marks=()):
    hospitals = {"H001": {"lat": A[0], "lon": A[1]}, "H002": {"lat": B[0], "lon": B[1]}}
    asked = []

    class Source:
        def plan(self, a, b, around=()):
            asked.append(list(around))
            return replies[min(len(asked), len(replies)) - 1]
    p = P.Plans(SimpleNamespace(google=Source(), mapbox=Source()), SimpleNamespace(store=SimpleNamespace(hospitals=lambda: hospitals)), 60)
    p.obstructions = lambda: (setattr(p, "seen", ("m", list(marks))), list(marks))[1]
    return p, asked


raw = lambda path, s=700: {k: v for k, v in way(s, path=path).items() if k not in ("blocked_by", "blocked_sure", "doubtful", "delay_s")}
SHUT = {"kind": "closed", "road": "MG Road", "line": [[28.444, 77.04], [28.446, 77.04]], "why": "", "sure": True}


def test_mapbox_is_asked_once_more_for_a_way_round_a_closure_and_others_are_rejected():
    p, asked = plans([Answer("mapbox", "ok", [raw(EAST)]), Answer("mapbox", "ok", [raw(EAST, 650), raw(WEST, 900)])], [SHUT])
    found = p.plan("mapbox", "H001", "H002")
    assert len(asked) == 2 and len(asked[1]) == 1
    assert found["routes"][found["current"]]["path"] == WEST and [r["blocked_by"] for r in found["routes"]] == [[], ["MG Road"]] and found["obstructions"] == [SHUT]


def test_when_the_closure_is_lifted_the_way_is_free_again():
    p, _ = plans([Answer("mapbox", "ok", [raw(EAST)])])
    found = p.plan("mapbox", "H001", "H002", WEST)
    assert found["routes"][0]["blocked_by"] == [] and kinds(found["advice"]) == ["changed"]


@pytest.mark.parametrize("state", ["refused", "unavailable", "busy", "unconfigured"])
def test_no_answer_is_said_and_nothing_takes_its_place(state):
    p, _ = plans([Answer("google", state, why="made up")])
    found = p.plan("google", "H001", "H002")
    assert found["routes"] == [] and found["state"] == state and kinds(found["advice"]) == ["unavailable"] and found["provider"] == "google"


def test_wrong_places_are_refused():
    p, asked = plans([])
    for ends in (("H001", "H001"), ("H001", "H999")):
        with pytest.raises(Refused):
            p.plan("google", *ends)
    assert not asked

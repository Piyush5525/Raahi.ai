"""Area 4, position. Expected results: other/docs/backend_test_plan.md."""
import pytest

from wf_world import at, line, until, w  # noqa: F401

SEE = ("sender", "dispatcher", "driver", "receiver")


def shown(w, case):
    """The position and estimate as each of the five users gets them."""
    out = {u: w.get(u, f"/cases/{case}") for u in SEE}
    out["authority"] = w.get("authority", "/alerts")["alerts"][0]
    return {u: (v["position"], v["eta"]) for u, v in out.items()}


def near(position, x, y):
    return abs(position["lat"] - at(x, y)["lat"]) < 1e-4 and abs(position["lon"] - at(x, y)["lon"]) < 1e-4


@pytest.mark.parametrize("minutes", [1, 5, 15])
def test_no_position_for_some_minutes(w, minutes):
    case = w.case("on_the_way")
    w.drive(case, [(0, 3000), (0, 2950)])
    for position, eta in shown(w, case).values():
        assert position["age_s"] == 0 and position["stale"] is False and eta["live_position"] is True
    w.tick(minutes * 60, 1)
    for user, (position, eta) in shown(w, case).items():
        assert position["age_s"] == minutes * 60 and position["stale"] is True, user
        assert eta["live_position"] is False, user
    assert w.get("dispatcher", "/cases")["cases"][0]["position"]["age_s"] == minutes * 60


def test_thirty_seconds_is_the_limit(w):
    case = w.case("on_the_way")
    w.drive(case, [(0, 3000)])
    w.tick(30)
    assert w.get("sender", f"/cases/{case}")["position"]["stale"] is False
    w.tick(1)
    assert w.get("sender", f"/cases/{case}")["position"]["stale"] is True


def test_no_position_at_all_is_said(w):
    case = w.case("on_the_way")
    w.tick(300)
    seen = w.get("receiver", f"/cases/{case}")
    assert seen["position"] is None and seen["eta"]["live_position"] is False


def test_live_updates_keep_telling_the_age(w):
    case = w.case("on_the_way")
    w.drive(case, [(0, 3000)])
    with w.live("receiver") as ws, w.live("authority") as police:
        assert until(ws, "position")[-1]["position"]["age_s"] == until(police, "position")[-1]["position"]["age_s"] == 0
        for minutes in (1, 5, 15):
            w.clock.now = __import__("datetime").datetime.fromisoformat(w.flow.store.position(case)["at"]) + __import__("datetime").timedelta(minutes=minutes)
            for socket in (ws, police):
                said = until(socket, "position")[-1]
                assert said["position"]["stale"] is True and said["position"]["age_s"] == minutes * 60 and said["eta"]["live_position"] is False


@pytest.mark.parametrize("restart", [False, True])
def test_an_old_position_arriving_late_is_ignored(w, restart):
    case = w.case("on_the_way")
    w.post("driver", f"/cases/{case}/position", {**at(0, 3000), "seq": 10})
    if restart:
        w.restart()
    w.tick(2)
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 3100), "seq": 9})
    assert near(said["position"], 0, 3000) and said["ignored"] == "older" and said["position"]["age_s"] == 2
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 3000), "seq": 10})
    assert said["ignored"] == "older"
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 2980), "seq": 11})
    assert near(said["position"], 0, 2980) and said["ignored"] is None


def test_a_position_measured_long_ago_is_not_shown_as_new(w):
    """The phone was without a network and now sends what it measured 10 minutes ago."""
    case = w.case("on_the_way")
    w.tick(700)
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 2000), "seq": 1, "age_s": 600})
    assert said["position"]["age_s"] == 600 and said["position"]["stale"] is True and said["eta"]["live_position"] is False
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 1500), "seq": 2, "age_s": 5})
    assert said["position"]["age_s"] == 5 and said["position"]["stale"] is False
    said = w.post("driver", f"/cases/{case}/position", {**at(0, 2500), "seq": 3, "age_s": 300})  # older than the one before
    assert said["ignored"] == "older" and near(said["position"], 0, 1500)


def test_an_old_position_starts_no_alert_and_no_near_message(w):
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.tick(900)
    for k, y in enumerate((-2500, -2560, -2620)):
        w.post("driver", f"/cases/{case}/position", {**at(0, y), "seq": k, "age_s": 200 - k})
    assert w.alert(case)["public"] == [] and w.events("receiving:demo-south", "ambulance_near") == []


def test_a_wrong_jump_is_not_shown(w):
    case = w.case("on_the_way")
    w.drive(case, line(0, 3500, 0, 3200))
    said = w.drive(case, [(4000, -3000)])
    assert said["ignored"] == "jump" and near(said["position"], 0, 3200) and said["position"]["age_s"] == 5
    said = w.drive(case, [(0, 3100)])
    assert said["ignored"] is None and near(said["position"], 0, 3100)
    assert w.events("receiving:demo-south", "ambulance_near") == []


def test_a_real_new_place_is_believed_when_a_second_position_agrees(w):
    """After an hour... or the first position was the wrong one: two that agree are believed."""
    case = w.case("on_the_way")
    w.drive(case, [(4000, -3000)])  # wrong, but there is nothing to compare it with
    assert w.drive(case, [(0, 3000)])["ignored"] == "jump"
    said = w.drive(case, [(0, 2950)])
    assert said["ignored"] is None and near(said["position"], 0, 2950)


def test_far_away_after_a_long_silence_is_no_jump(w):
    case = w.case("on_the_way")
    w.drive(case, [(0, 3000)])
    w.tick(600)
    assert w.drive(case, [(0, -1500)])["ignored"] is None


def test_far_outside_the_city_is_refused(w):
    case = w.case("on_the_way")
    w.post("driver", f"/cases/{case}/position", {"lat": 19.07, "lon": 72.87}, 422)
    w.post("driver", f"/cases/{case}/position", {"lat": 0, "lon": 0}, 422)


def test_a_driver_on_another_road(w):
    """Our estimate goes south; the driver goes east first. Positions count, the estimate follows, the alert is ahead of the driver."""
    case = w.case("on_the_way")
    w.act(case, "approve_public")
    w.drive(case, line(0, 3000, 1500, 3000))
    area = w.alert(case)["public"][-1]
    assert area["state"] == "active" and area["road"] == "East Road 6" and area["area"]["lon"] > at(1500, 0)["lon"]
    before = w.get("driver", f"/cases/{case}")["eta"]["distance_m"]
    w.drive(case, line(1500, 3000, 3000, 3000))
    after = w.get("driver", f"/cases/{case}")
    assert near(after["position"], 3000, 3000) and after["eta"]["distance_m"] > before

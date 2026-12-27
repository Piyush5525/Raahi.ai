"""Everybody does anything in any order, also at the same moment and with restarts in between. The rules here must always hold."""
import random
from concurrent.futures import ThreadPoolExecutor

import pytest
from wf_world import DEMO, STEPS, at, w  # noqa: F401

RECEIVER = {org: name for name, org in DEMO["users"].items() if name.startswith("receiver")}
HOSPITALS, AMBULANCES = [h["id"] for h in DEMO["hospitals"]], [a["id"] for a in DEMO["ambulances"]]
RUNNING = ("open", "waiting_for_confirmation")


def anything(w, r, cases):
    """(user, path, body) of one action, mostly by the right person but not always at the right time."""
    c = r.choice(cases)
    case, alert = w.flow.store.case(c), None
    driver, hospital = (case["ambulance"] or {}).get("driver", "driver"), RECEIVER.get(case["receiving"], "receiver")
    alert, me = case["alert_id"], f"/cases/{c}"
    choices = [*[(driver, me + "/steps", {"step": w.flow._next(case) or "accepted"})] * 7, (driver, me + "/steps", {"step": r.choice(STEPS)}),
               *[(driver, me + "/position", {**at(r.randrange(0, 900), 0), "age_s": r.choice([0, 0, 400])})] * 3,
               *[(hospital, me + "/answer", {"answer": r.choice(["accepted", "accepted", "declined"]), "reason": "full"})] * 2,
               *[("dispatcher", me + "/assign", {"ambulance_id": r.choice(AMBULANCES), "basic_reason": "near", "reason": r.choice([None, "broken"])})] * 2,
               ("sender", me + "/hospital", {"receiving_hospital": r.choice(HOSPITALS), "reason": "family"}),
               (hospital, me + "/received", {}), (hospital, me + "/not-arrived", {}), ("dispatcher", me + "/free-ambulance", {"reason": "back"}),
               (driver, me + "/help", {"kind": "breakdown"}), (r.choice(["sender2", "driver4", "receiver2"]), me + "/cancel", {"reason": "not mine"})]
    if alert:
        choices += [("authority", f"/alerts/{alert}/action", {"action": a}) for a in ("approve_public", "approve_public", "pause_public", "resume_public", "stop_public", "clearing")]
    return ("sender", me + "/cancel", {"reason": "improved"}) if r.random() < 0.01 else r.choice(choices)


def assert_plain(w, user, path, body):
    """Done, or refused with a reason. Never an error of the server, and never done by somebody it does not belong to."""
    code = w.raw(user, "POST", path, body).status_code
    wrong_role = body == {"reason": "not mine"}
    assert code == (404 if user == "sender2" else 403) if wrong_role else code in (200, 404, 409, 422)


def rules(w, cases):
    store = w.flow.store
    now = {c: store.case(c) for c in cases}
    busy = [c["ambulance"]["id"] for c in now.values() if c["status"] == "open" and c["ambulance"]]
    assert len(busy) == len(set(busy)), "one ambulance, two jobs"
    listed = {c["id"] for c in w.flow.cases("sender", "sending_hospital")}
    for name, c in now.items():
        assert name in listed, "a case is lost"
        assert (c["closed_at"] is None) == (c["status"] in RUNNING)
        assert c["status"] == "open" or store.track_size(name) == 0, "the raw track is kept"
        done = [(s["attempt"], s["step"]) for s in store.steps(name) if s["step"] in STEPS]
        for attempt in {a for a, _ in done}:
            steps = [s for a, s in done if a == attempt]
            assert steps == STEPS[:len(steps)], "steps left out, twice or in the wrong order"
        if c["status"] == "open" and c["driver_step"] in ("patient_on_board", "on_the_way"):
            assert c["alert_id"], "critical, and the authority was not told"
    for a in store.alerts():
        c, active = now[a["case_id"]], [p for p in a["public"] if p["state"] == "active"]
        assert len(active) <= 1 and all(p["simulated"] and p["label"] == "SIMULATED" and p["sent"]["simulated"] for p in a["public"])
        if active:
            assert a["public_approval"]["state"] == "approved" and not a["ended_at"] and c["driver_step"] == "on_the_way"
        if not a["ended_at"]:
            assert c["alert_id"] == a["id"] and c["status"] == "open" and c["driver_step"] in ("patient_on_board", "on_the_way")


@pytest.mark.parametrize("seed", range(6))
def test_any_order_with_restarts(w, seed):
    r, cases, ended = random.Random(seed), [w.case(answer=None) for _ in range(2)], {}
    for _ in range(120):
        user, path, body = anything(w, r, cases)
        assert_plain(w, user, path, body)
        if r.random() < 0.15:
            w.tick(r.choice([1, 30, 130, 700]), every=10)
        if r.random() < 0.03:
            w.restart(r.choice([0, 20, 2000]))
        rules(w, cases)
        for c in cases:
            status = w.flow.store.case(c)["status"]
            assert ended.get(c, status) == status, "a finished case came back"
            if status in ("closed", "cancelled"):
                ended[c] = status
    w.tick(8000, every=60)
    boxes = ["service", "authority", "sending:demo-north", *(f"receiving:{h}" for h in HOSPITALS)]
    said = [len(w.events(b)) for b in boxes]
    w.tick(20000, every=400)
    assert [len(w.events(b)) for b in boxes] == said  # nobody is reminded for ever


@pytest.mark.parametrize("seed", range(3))
def test_eight_people_at_the_same_moment(w, seed):
    cases = [w.case(answer=None) for _ in range(3)]
    for user in ("sender2", "authority", "dispatcher", *RECEIVER.values(), *(a["driver"] for a in DEMO["ambulances"])):
        w.token(user)

    def person(n):
        r = random.Random(100 * seed + n)
        for k in range(40):
            user, path, body = anything(w, r, cases)
            assert_plain(w, user, path, body)
            if k % 5 == 0:
                w.flow.tick()

    with ThreadPoolExecutor(8) as people:
        list(people.map(person, range(8)))
    rules(w, cases)

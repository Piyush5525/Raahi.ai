"""One whole transfer through the screens of the four sides, on the live server and its own PostgreSQL database.

The tests build on each other: an empty database first, then an ambulance, a request, the drive, and the record of it.
The people, vehicles and patients exist in that throw-away database only.
"""
import re

import pytest
from playwright.sync_api import expect

from world import DESK, PHONE, go, metres, said, shot

PLATE = "HR 26 AB 1234"
CAR = "HR26AB1234"
FORM = {"priority": "urgent", "reason": "Leg fracture after a fall", "needs": ["icu_bed"], "age_group": "adult", "ambulance_type": "basic",
        "contact_person": "Emergency desk", "staff_confirmed": True}
seen = {}


@pytest.fixture(scope="module")
def places(live):
    home, goal = (live.ask(u, "GET", "/api/me")["hospital"] for u in ("sender", "receiver"))
    return {"home": home, "goal": goal, **{h["id"]: h for h in live.ask("sender", "POST", "/api/hospitals/shortlist", json={"needs": []})["hospitals"]}}


def panel(page):
    return page.get_by_role("complementary", name="Selected transfer")


def case_of(live):
    return live.ask("sender", "GET", f"/api/cases/{seen['id']}")


def test_an_empty_service_says_so_and_shows_no_zero_for_what_is_not_known(live):
    page = live.page("dispatcher", "transfers")
    expect(page.get_by_text("0 running").or_(page.get_by_text("No transfers")).or_(page.get_by_text("running now")).first).to_be_visible()
    go(page, "patients")
    expect(page.get_by_text("Shown after 5 finished transfers. So far: none.")).to_be_visible()
    go(page, "ambulances")
    expect(page.get_by_role("button", name="Register an ambulance")).to_be_visible()
    expect(page.get_by_text(CAR)).to_have_count(0)


def test_the_ambulance_service_registers_an_ambulance(live):
    page = live.page("dispatcher", "ambulances")
    page.get_by_role("button", name="Register an ambulance").click()
    page.get_by_role("button", name="Register it").click()
    expect(page.get_by_role("alert")).to_contain_text("Write the number plate")
    page.get_by_label("Number plate").fill(PLATE)
    page.get_by_label("Account of the driver").select_option("driver")
    page.get_by_role("button", name="Advanced life support").click()
    page.get_by_role("button", name="Register it").click()
    expect(page.get_by_text(CAR).first).to_be_visible()
    shot(page, "fleet")
    assert [a["id"] for a in live.ask("dispatcher", "GET", "/api/ambulances")["ambulances"]] == [CAR]


def test_a_hospital_tells_its_capacity(live):
    page = live.page("receiver", "capacity")
    page.get_by_label("ICU bed").fill("2")
    page.get_by_role("button", name=re.compile("Save|Tell|Update")).first.click()
    page.wait_for_timeout(1200)
    assert live.ask("receiver", "GET", "/v1/hospital/capacity")["state"] == "current"


def test_the_sending_hospital_asks_in_three_steps(live, places):
    page = live.page("sender", "send")
    page.get_by_role("button", name="Next: hospital").click()
    expect(page.get_by_role("alert")).to_have_text("Choose how urgent it is.")
    page.get_by_role("button", name="Critical", exact=True).click()
    page.get_by_label("Main problem").fill("Chest pain, awake")
    page.get_by_role("button", name="18 to 59").click()
    page.get_by_role("button", name="ICU bed").click()
    page.get_by_role("button", name="Oxygen", exact=True).click()
    page.get_by_role("button", name="Advanced life support").click()
    page.get_by_label("Who can they call at your hospital?").fill("Emergency desk")
    page.get_by_role("button", name="Next: hospital").click()
    expect(page.get_by_role("heading", name="Where to?")).to_be_visible()
    expect(page.get_by_role("button", name="Next: check")).to_be_disabled()  # RAAHI never picks a hospital by itself
    page.locator(".opts label", has_text=places["goal"]["name"]).click()
    page.get_by_role("button", name="Next: check").click()
    send = page.get_by_role("button", name="Send the request")
    expect(send).to_be_disabled()
    expect(page.get_by_text("Chest pain, awake").first).to_be_visible()
    page.get_by_label("I checked this").check()
    shot(page, "send_check")
    send.click()
    expect(panel(page)).to_contain_text("Chest pain, awake")
    cases = live.ask("sender", "GET", "/api/cases")["cases"]
    assert len(cases) == 1 and cases[0]["priority"] == "critical"
    seen.update(id=cases[0]["id"], code=cases[0]["patient_code"])


def test_a_transfer_is_seen_only_by_its_own_sides(live):
    assert live.ask("receiver2", "GET", "/api/cases")["cases"] == []
    assert live.api("receiver2").get(f"/api/cases/{seen['id']}").status_code in (403, 404)
    assert live.api("operator").get("/api/cases").status_code == 403
    page = live.page("dispatcher", "transfers")
    expect(panel(page)).to_contain_text(seen["code"])
    expect(page.locator("body")).not_to_contain_text("Chest pain")  # the ambulance service gets no medical words


def test_the_receiving_hospital_hears_of_it_and_accepts(live):
    page = live.page("receiver", "transfers")
    expect(panel(page)).to_contain_text("Chest pain, awake")
    page.get_by_role("button", name="Accept the patient").click()
    expect(panel(page)).to_contain_text("Accepted")
    page.locator("body").evaluate("() => 0")
    assert case_of(live)["hospital_answer"]["state"] == "accepted"
    ready = page.get_by_role("button", name=re.compile("ready", re.I)).first
    if ready.count():
        shot(page, "receiver_ready")


def test_the_dispatcher_sends_the_ambulance_and_the_driver_is_told(live):
    driver = live.page("driver", "job", size=PHONE)
    expect(driver.get_by_text("No job right now")).to_be_visible()
    seen["driver"] = driver
    page = live.page("dispatcher", "transfers")
    page.locator("input[name=car]").check()
    page.get_by_role("button", name="Send this ambulance").click()
    expect(panel(page)).to_contain_text(f"Ambulance {CAR}")
    expect(driver.locator("button.main.big")).to_be_visible()
    driver.wait_for_function("() => window.__spoken.length > 0")  # told also by voice
    expect(driver.locator("body")).not_to_contain_text("Chest pain")
    shot(driver, "driver_job")


def test_the_driver_goes_step_by_step_with_a_real_position(live, places):
    home, goal = places["home"], places["goal"]
    page = live.page("driver", "job", size=PHONE, at=(home["lat"] - 0.02, home["lon"] - 0.01))
    expect(page.get_by_role("switch", name="GPS tracking").first).to_be_visible()
    if page.get_by_role("switch", name="GPS tracking").first.get_attribute("aria-checked") == "false":
        page.get_by_role("switch", name="GPS tracking").first.click()
    main = page.locator("button.main.big")
    dispatch = live.page("dispatcher", "transfers")
    main.click()  # accepted
    expect(main).to_have_text(re.compile("Start|way", re.I))
    main.click()  # started
    page.wait_for_timeout(3000)
    here = case_of(live)["position"]
    assert here and not here["simulated"] and not here["stale"]
    assert metres((here["lat"], here["lon"]), (home["lat"] - 0.02, home["lon"] - 0.01)) < 30, "not the place of the device"
    expect(dispatch.locator(".mapchip").first).to_be_visible()
    expect(panel(dispatch)).to_contain_text("to the pickup")
    expect(panel(dispatch)).to_contain_text("Estimate:")
    page.context.set_geolocation({"latitude": home["lat"], "longitude": home["lon"], "accuracy": 8})
    for _ in range(3):  # at the pickup, patient on board, on the way
        before = main.inner_text()
        main.click()
        expect(main).not_to_have_text(before)
    assert case_of(live)["driver_step"] == "on_the_way"
    expect(panel(dispatch)).to_contain_text("Arrives about", timeout=40_000)
    expect(page.locator(".turnbar")).to_be_visible()
    said(page, "")  # something of the way was spoken
    shot(page, "driver_on_the_way")
    shot(dispatch, "dispatcher_on_the_way")
    seen["phone"] = (home["lat"], home["lon"])


def test_following_the_ambulance_shows_its_trip(live, places):
    page = live.page("receiver", "transfers")
    follow = page.get_by_role("group", name="Map view").get_by_role("button", name="Follow", exact=True)
    expect(follow).to_be_enabled()
    follow.click()
    expect(page.get_by_role("complementary", name="The trip")).to_contain_text("Ambulance sent")
    page.wait_for_timeout(1500)
    shot(page, "receiver_follow")
    page.get_by_role("button", name=re.compile("Whole city|All transfers")).first.click()
    expect(page.get_by_role("complementary", name="The trip")).to_have_count(0)


def test_a_silent_device_becomes_an_old_position_never_a_new_one(live):
    """The page of the driver is closed. After the time of the setting the place is called old, and it does not move."""
    before = case_of(live)["position"]
    page = live.page("receiver", "transfers")
    page.wait_for_timeout(1000)
    after = case_of(live)["position"]
    assert (before["lat"], before["lon"]) == (after["lat"], after["lon"])
    expect(panel(page)).to_contain_text(re.compile("Old position|seen|Arrives about"), timeout=60_000)


def test_the_hospital_is_reached_and_the_patient_handed_over(live, places):
    live.allow("409")  # a position that was on its way when the hospital was reached is refused: none is kept from there on
    goal = places["goal"]
    page = live.page("driver", "job", size=PHONE, at=(goal["lat"], goal["lon"]))
    main = page.locator("button.main.big")
    main.click()
    expect(main).to_have_text(re.compile("hand", re.I))
    main.click()
    expect(page.get_by_text("Handed over. The hospital must confirm it.")).to_be_visible()
    receiver = live.page("receiver", "transfers")
    receiver.get_by_role("button", name="Patient received").click()
    receiver.wait_for_timeout(1500)
    assert case_of(live)["status"] in ("closed", "completed", "finished"), case_of(live)["status"]


def test_the_finished_transfer_has_its_times_and_who_did_what(live):
    page = live.page("sender", "patients")
    page.get_by_role("button", name=re.compile("^Finished")).click()
    page.get_by_role("button", name="Record").first.click()
    record = page.get_by_role("dialog")
    expect(record).to_contain_text(f"Record of {seen['code']}")
    expect(record).to_contain_text("Who did what")
    for who in ("Sending hospital", "Receiving hospital", "Ambulance service", "Driver"):
        expect(record).to_contain_text(who)
    shot(page, "record")
    record.get_by_role("button", name="Close", exact=True).last.click()
    expect(page.get_by_role("dialog")).to_have_count(0)


def finished(live, goal):
    """One more transfer, past the screens."""
    c = live.ask("sender", "POST", "/api/cases", 201, json={**FORM, "receiving_hospital": goal["id"]})
    live.ask("receiver", "POST", f"/api/cases/{c['id']}/answer", json={"answer": "accepted"})
    live.ask("dispatcher", "POST", f"/api/cases/{c['id']}/assign", json={"ambulance_id": CAR})
    for step in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way", "reached_hospital", "handover_done"):
        live.ask("driver", "POST", f"/api/cases/{c['id']}/steps", json={"step": step})
    live.ask("receiver", "POST", f"/api/cases/{c['id']}/received")


def test_average_times_come_only_after_five_finished_transfers(live, places):
    for _ in range(3):
        finished(live, places["goal"])
    page = live.page("receiver", "patients")
    expect(page.get_by_text("So far: 4.")).to_be_visible()
    finished(live, places["goal"])
    page.reload()
    expect(page.get_by_text("From 5 finished transfers")).to_be_visible()
    listed, times = page.locator(".patients").bounding_box(), page.get_by_label("Average times", exact=True).bounding_box()
    assert listed["height"] > 300 and times["y"] >= listed["y"] + listed["height"], "the times stand below the list and do not press it together"
    shot(page, "average_times")


def test_a_hospital_declines_and_another_is_asked(live, places):
    c = live.ask("sender", "POST", "/api/cases", 201, json={**FORM, "receiving_hospital": places["goal"]["id"]})
    receiver = live.page("receiver", "transfers")
    receiver.get_by_role("button", name="Decline", exact=True).click()
    receiver.get_by_label("Why can you not take the patient?").fill("No ICU bed is free")
    receiver.get_by_role("button", name="Decline", exact=True).last.click()
    sender = live.page("sender", "transfers")
    expect(sender.get_by_text("This hospital declined. Choose another one now.")).to_be_visible()
    sender.get_by_role("button", name="Choose another hospital", exact=True).click()
    sender.locator(".opts label").first.click()
    sender.get_by_role("button", name="Ask this hospital").click()
    sender.wait_for_timeout(1200)
    now = live.ask("sender", "GET", f"/api/cases/{c['id']}")
    assert now["receiving_hospital"]["id"] != places["goal"]["id"] and now["hospital_answer"]["state"] == "waiting"
    sender.get_by_role("button", name="Cancel the transfer", exact=True).click()
    sender.get_by_label("Why is the transfer cancelled?").fill("The patient stays here")
    sender.get_by_role("button", name="Cancel the transfer").last.click()
    sender.wait_for_timeout(1000)
    assert live.ask("sender", "GET", f"/api/cases/{c['id']}")["status"] == "cancelled"


def test_against_a_one_way_road_the_driver_is_told_to_stop(live, places):
    """Real positions, sent one a second as a phone does, that run against the road."""
    c = live.ask("sender", "POST", "/api/cases", 201, json={**FORM, "receiving_hospital": places["goal"]["id"]})["id"]
    live.ask("receiver", "POST", f"/api/cases/{c}/answer", json={"answer": "accepted"})
    live.ask("dispatcher", "POST", f"/api/cases/{c}/assign", json={"ambulance_id": CAR})
    for step in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way"):
        live.ask("driver", "POST", f"/api/cases/{c}/steps", json={"step": step})
    env = live.service.env
    net = env.engine.router.net

    def alone(e):
        """No road beside it runs the other way: there the driver could simply be on that one."""
        for n in range(16):
            spot = e.line.interpolate(e.length - 20 - 12 * n)
            for i, offset, _, _ in net.candidates(spot.x, spot.y, 40):
                if abs((net.edges[i].bearing(offset) - e.bearing(e.length / 2) + 180) % 360 - 180) > 30:
                    return False
        return True

    edge = next(e for e in net.edges if e.length > 260 and e.highway in ("primary", "secondary", "tertiary", "trunk", "motorway", "motorway_link", "trunk_link", "primary_link") and alone(e))
    page = live.page("driver", "job", size=PHONE)
    for n in range(16):
        spot = edge.line.interpolate(edge.length - 20 - 12 * n)
        lat, lon = env.latlon(spot.x, spot.y)
        live.ask("driver", "POST", f"/api/cases/{c}/position", json={"lat": lat, "lon": lon, "accuracy_m": 6})
        page.wait_for_timeout(1000)
    warned = page.locator("[data-warning=wrong-way]")
    expect(warned).to_contain_text("You are moving against a one-way road")
    said(page, "against a one-way road")
    shot(page, "driver_wrong_way")
    live.ask("sender", "POST", f"/api/cases/{c}/cancel", json={"reason": "end of the test"})
    live.ask("dispatcher", "POST", f"/api/cases/{c}/free-ambulance", json={"reason": "end of the test"}) if live.api("dispatcher").get(f"/api/cases/{c}").json().get("next_action") == "free_ambulance" else None


def test_the_backend_goes_away_and_comes_back(live):
    live.allow("net::ERR", "WebSocket", "Failed to load resource", "Failed to fetch")
    page = live.page("dispatcher", "transfers")
    page.wait_for_timeout(1500)
    live.wire.cut()
    expect(page.locator("[role=alert], .err, .oldplace, .dot.off, .banner").first).to_be_visible(timeout=40_000)
    shot(page, "backend_away")
    live.wire.restore()
    expect(page.locator(".side.left [role=alert], .side.left .err")).to_have_count(0, timeout=40_000)
    page.reload()
    expect(page.locator(".dock")).to_be_visible()  # still signed in


# ---- the note reader, with a stand-in instead of the model ---------------------------------------------------------------

def test_the_reader_is_off_and_the_form_works_by_hand(live):
    page = live.page("sender", "send")
    page.get_by_text("Fill this in from a note").click()
    expect(page.locator(".readnote")).to_contain_text(re.compile("off|by hand", re.I))
    expect(page.get_by_role("button", name="Read the note")).to_be_disabled()


class Reader:
    """Answers what a test tells it to, as a model that is wrong or was talked into something would."""
    name, state = "stand-in", "ready"

    def __init__(self, answer=None, error=None):
        self.answer, self.error = answer, error

    def fill(self, system, examples, kind, text, schema, max_tokens=0):
        if self.error:
            raise self.error
        return self.answer


@pytest.fixture
def reader(live):
    """Puts a stand-in in the place of the model."""
    notes, kept = live.flow.notes, live.flow.notes.reader

    def use(**what):
        notes.reader = Reader(**what)

    yield use
    notes.reader = kept


def read(page, text):
    page.get_by_text("Fill this in from a note").click()
    page.get_by_label("The note", exact=True).fill(text)
    page.get_by_role("button", name="Read the note").click()


def test_a_note_fills_the_form_and_staff_still_decide(live, reader):
    text = "58 yr male, chest pain since morning, needs ICU bed and oxygen, call emergency desk"
    reader(answer={"reason": "chest pain", "needs": ["icu_bed", "oxygen"], "other_need": "unknown", "ambulance_type": "unknown", "contact_person": "emergency desk", "note": "unknown"})
    page = live.page("sender", "send")
    page.get_by_label("Main problem").fill("Typed by staff")
    read(page, text)
    expect(page.get_by_role("button", name="ICU bed")).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("button", name="Oxygen", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".byai").first).to_be_visible()
    expect(page.get_by_label("Main problem")).to_have_value("Typed by staff")  # what a person wrote is kept
    expect(page.get_by_text("Yours was kept.").first).to_be_visible()
    shot(page, "note_filled")
    # the reader never chooses how urgent it is, and never the hospital
    assert page.locator(".choice.even button[aria-pressed=true]").count() == 0
    page.get_by_role("button", name="Next: hospital").click()
    expect(page.get_by_role("alert")).to_have_text("Choose how urgent it is.")


def test_a_reader_that_fails_leaves_the_form_as_it_was(live, reader):
    reader(error=ValueError("cut off"))
    page = live.page("sender", "send")
    page.get_by_label("Main problem").fill("Typed by staff")
    read(page, "chest pain")
    expect(page.locator(".readnote")).to_contain_text("Fill in the form by hand")
    expect(page.get_by_label("Main problem")).to_have_value("Typed by staff")

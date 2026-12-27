"""One full SIMULATED patient transfer through the API, with every user, and a check at each step.

    .venv\\Scripts\\python.exe scripts\\run_workflow.py            # its own server and an empty temporary database
    ... --save-examples                                          # also writes docs/frontend_handoff/examples
    ... --ai                                                     # also loads the AI model and reads one note

It takes about a minute. The waiting time for a hospital's answer is cut to 3 seconds for this run. It is a check
that the workflow runs from end to end, NOT a full test.
"""
import argparse
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")
EXAMPLES = ROOT / "docs" / "frontend_handoff" / "examples"
NOTE = "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk."
USERS = ("sender", "sender2", "dispatcher", "driver", "receiver", "receiver2", "authority")
problems = []


def check(what, good, detail=""):
    print(f"  {'ok  ' if good else 'FAIL'} {what}" + (f"  [{detail}]" if detail and not good else ""), flush=True)
    if not good:
        problems.append(what)


class People:
    """Every user signed in, each listening to its live updates, and a record of what was sent and answered."""

    def __init__(self, base, passwords):
        import httpx

        self.base, self.http, self.tokens = base, httpx.Client(base_url=base, timeout=60), {}
        self.calls, self.heard, self.sockets = {}, {u: [] for u in USERS}, []
        for user in USERS:
            reply = self.http.post("/api/login", json={"username": user, "password": passwords[user]})
            assert reply.status_code == 200, f"login of {user}: {reply.status_code}"
            self.tokens[user] = reply.json()["token"]
        self.record("sender", "POST", "/api/login", {"username": "sender", "password": "<from .env>"}, 200,
                    {"token": "<token>", "role": "sending_hospital", "username": "sender"})

    def record(self, user, method, path, body, code, answer):
        kept = self.calls.setdefault(f"{method} {path}", [])
        kind = lambda c: (c["status"], c["response"].get("ai") if isinstance(c["response"], dict) else None)  # the note helper has three good answers
        if sum(kind(c) == kind({"status": code, "response": answer}) for c in kept) < (1 if code < 400 else 3) and not any(c["response"] == answer for c in kept):
            kept.append({"user": user, "request": body, "status": code, "response": answer})

    def call(self, user, method, path, body=None, expect=200, query=None, **ids):
        reply = self.http.request(method, path.format(**ids), json=body, params=query, headers={"Authorization": f"Bearer {self.tokens[user]}"})
        answer = reply.json()
        self.record(user, method, path, body, reply.status_code, answer)
        if reply.status_code != expect:
            check(f"{user}: {method} {path} gives {expect}", False, f"{reply.status_code} {json.dumps(answer)[:300]}")
            if expect < 400:
                raise SystemExit("stopped: the workflow cannot go on")
        return answer

    def listen(self):
        from websockets.sync.client import connect

        ready = threading.Barrier(len(USERS) + 1)

        def follow(user):
            with connect(self.base.replace("http", "ws") + "/api/live") as ws:
                ws.send(json.dumps({"token": self.tokens[user]}))
                self.heard[user].append(json.loads(ws.recv()))
                ready.wait()
                try:
                    while True:
                        self.heard[user].append(json.loads(ws.recv()))
                except Exception:  # the server stopped
                    pass

        for user in USERS:
            threading.Thread(target=follow, args=(user,), daemon=True).start()
        ready.wait(20)

    def got(self, user, kind, seconds=6, **data):
        """The newest live event of a kind, waited for."""
        end = time.monotonic() + seconds
        while True:
            for e in reversed(self.heard[user]):
                if e["type"] == kind and all(e.get("data", {}).get(k) == v for k, v in data.items()):
                    return e
            if time.monotonic() > end:
                return None
            time.sleep(0.1)


def workflow(p, database):
    call, case_path = p.call, "/api/cases/{case}"
    print("1. Sign in and form")
    for user in USERS:
        call(user, "GET", "/api/me")
    call("sender", "GET", "/api/options")
    call("sender", "GET", "/api/ai")
    if os.environ.get("RAAHI_AI") == "off":
        note = call("sender", "POST", "/api/referrals/from-note", {"text": NOTE})
        check("with the AI off, the note helper says so and the form still works", note["ai"] == "off" and note["fields"] is None, str(note))
    needs = ["icu_bed", "cath_lab", "oxygen"]
    listed = call("sender", "POST", "/api/hospitals/shortlist", {"needs": needs})["hospitals"]
    check("the shortlist puts matching hospitals first", listed[0]["matches"] and not listed[-1]["matches"])

    print("2. Referral: everybody is told at the same moment")
    form = {"priority": "critical", "reason": "Heart attack, needs angiography", "needs": needs, "age_group": "senior", "ambulance_type": "advanced",
            "receiving_hospital": "demo-south", "contact_person": "Duty doctor, casualty desk", "note": "On oxygen, 4 litres",
            "ai_filled": [], "staff_confirmed": True, "request_id": f"example-{time.time_ns()}"}
    call("sender", "POST", "/api/cases", {**form, "note": "Call the son on 98765 43210"}, 422)
    call("sender", "POST", "/api/cases", {**form, "staff_confirmed": False}, 422)
    call("driver", "POST", "/api/cases", form, 403)
    made = call("sender", "POST", "/api/cases", form, 201)
    case = made["id"]
    check("sending the form twice makes one case", call("sender", "POST", "/api/cases", form, 201)["id"] == case)
    told = [p.got(u, "referral_received") for u in ("receiver", "dispatcher")]
    check("hospital and ambulance service are told in the same event", all(told) and told[0]["id"] == told[1]["id"])
    call("receiver2", "GET", case_path, expect=404, case=case)
    call("authority", "GET", case_path, expect=403, case=case)
    seen = call("dispatcher", "GET", case_path, case=case)
    check("the ambulance service sees no reason, note or age", "referral" not in seen)

    print("3. No answer: remind the hospital, warn the sender")
    check("the hospital is reminded", bool(p.got("receiver", "hospital_reminder", 8)))
    check("the sender is warned", bool(p.got("sender", "hospital_no_answer", 8)))

    print("4. Ambulance")
    call("dispatcher", "GET", "/api/ambulances")
    free = call("dispatcher", "GET", "/api/cases/{case}/ambulances", case=case)["ambulances"]
    check("the first free ambulance is of the right type", free[0]["right_type"])
    call("dispatcher", "POST", "/api/cases/{case}/assign", {"ambulance_id": "AMB-01"}, case=case)
    check("the driver gets the job", bool(p.got("driver", "job_assigned")))
    other = call("sender2", "POST", "/api/cases", {**form, "priority": "stable", "request_id": f"other-{time.time_ns()}"}, 201)["id"]
    call("dispatcher", "POST", "/api/cases/{case}/assign", {"ambulance_id": "AMB-01"}, 409, case=other)
    call("sender2", "POST", "/api/cases/{case}/cancel", {"reason": "SIMULATED: sent by mistake"}, case=other)
    call("receiver2", "POST", "/api/cases/{case}/answer", {"answer": "accepted"}, 404, case=other)

    print("5. The hospital declines, another one is chosen")
    step, steps = "/api/cases/{case}/steps", lambda s, expect=200: call("driver", "POST", "/api/cases/{case}/steps", {"step": s}, expect, case=case)
    steps("accepted")
    call("receiver", "POST", "/api/cases/{case}/answer", {"answer": "declined"}, 422, case=case)
    call("receiver", "POST", "/api/cases/{case}/answer", {"answer": "declined", "reason": "SIMULATED: cath lab is being repaired"}, case=case)
    check("the driver is told of the decline", bool(p.got("driver", "hospital_declined")))
    call("receiver", "GET", case_path, expect=404, case=case)
    again = call("sender", "POST", "/api/hospitals/shortlist", {"needs": needs, "case_id": case})["hospitals"]
    check("the shortlist leaves out the hospital that declined", "demo-south" not in [h["id"] for h in again])
    call("sender", "POST", "/api/cases/{case}/hospital", {"receiving_hospital": "demo-east"}, case=case)
    check("the driver is told of the new hospital at once", bool(p.got("driver", "hospital_changed", 3)))
    check("the new hospital gets the request", bool(p.got("receiver2", "referral_received")))
    call("receiver2", "POST", "/api/cases/{case}/answer", {"answer": "accepted_with_limits", "limits": "SIMULATED: ICU bed free in 30 minutes",
                                                            "cannot_provide": []}, case=case)

    print("6. Driver to the patient")
    call("driver", "POST", "/api/cases/{case}/equipment-check", {"items": {"stretcher": True, "oxygen": True, "monitor": False}}, case=case)
    check("missing equipment warns the ambulance service", bool(p.got("dispatcher", "equipment_warning")))
    steps("patient_on_board", 409)
    check("missing equipment does not block the start", steps("started")["driver_step"] == "started")
    check("a second tap changes nothing", steps("started")["repeated"] is True)
    link = call("driver", "GET", "/api/cases/{case}/navigation", case=case)
    check("the map link goes to the patient first", link["to"] == "pickup" and link["google_maps_url"].startswith("https://www.google.com/maps/dir/?api=1&destination="))
    place = call("driver", "POST", "/api/cases/{case}/position", {"lat": 28.5930, "lon": 77.2300, "seq": 1}, case=case)
    check("the position gives an arrival range", place["eta"]["minutes_low"] <= place["eta"]["minutes"] <= place["eta"]["minutes_high"])
    call("driver", "POST", "/api/cases/{case}/help", {"kind": "blocked"}, case=case)
    check("help reaches the ambulance service", bool(p.got("dispatcher", "help_needed")))
    call("dispatcher", "POST", "/api/cases/{case}/help/seen", case=case)
    steps("reached_patient")
    call("driver", "POST", "/api/cases/{case}/position", {"lat": 28.5995, "lon": 77.2190, "seq": 2}, case=case)
    steps("patient_on_board")

    print("7. Authority, then the SIMULATED public alert")
    first, later = p.got("authority", "emergency_started"), p.got("dispatcher", "step_done", step="patient_on_board")
    check("the authority is told before anybody else", bool(first and later) and first["id"] < later["id"])
    alert = call("authority", "GET", "/api/alerts")["alerts"][0]["id"]
    shown = json.dumps([call("authority", "GET", "/api/alerts/{alert}", alert=alert), first])
    hidden = [made["patient_code"], case, "Heart", "cath", "senior", "Demo ", "icu"]
    check("the authority sees nothing about the patient", not [h for h in hidden if h in shown], str([h for h in hidden if h in shown]))
    act = lambda a, expect=200: call("authority", "POST", "/api/alerts/{alert}/action", {"action": a}, expect, alert=alert)
    act("acknowledge")
    act("approve_public", 409)
    check("no public alert exists before the authority approves", not p.got("authority", "public_alert_started", 0.1))
    act("clearing")
    check("the driver hears that the way is being cleared", bool(p.got("driver", "authority_clearing")))
    steps("on_the_way")
    check("the hospital is told that the ambulance left", bool(p.got("receiver2", "ambulance_left")))
    check("the map link now goes to the new hospital", call("driver", "GET", "/api/cases/{case}/navigation", case=case)["hospital"]["id"] == "demo-east")
    public = act("approve_public")["public"][0]
    check("the public alert is SIMULATED and reaches nobody", public["simulated"] and public["sent"]["people_reached"] == 0)
    print(f"       en: {public['text']['en']}\n       hi: {public['text']['hi']}")

    print("8. The hospital gets ready while the SIMULATED ambulance drives (30 times normal speed)")
    call("dispatcher", "POST", "/api/demo/cases/{case}/drive", {"action": "start", "speed": 30, "auto_steps": False}, case=case)
    call("receiver2", "POST", "/api/cases/{case}/checklist/{item}", {"status": "arranging", "who": "ICU nurse in charge"}, case=case, item="icu_bed")
    check("the driver and sender hear what is missing", bool(p.got("driver", "readiness_changed") and p.got("sender", "readiness_changed")))
    for item in needs:
        call("receiver2", "POST", "/api/cases/{case}/checklist/{item}", {"status": "ready", "who": "ICU nurse in charge"}, case=case, item=item)
    call("receiver2", "POST", "/api/cases/{case}/gate", {"gate": "Gate 1, Ambulance bay"}, case=case)
    check("everybody hears that the hospital is ready", bool(p.got("driver", "hospital_ready") and p.got("sender", "hospital_ready")))
    check("live positions arrive", bool(p.got("receiver2", "position")) and bool(p.got("authority", "position")))
    check("the public alert ends when the ambulance has passed", (p.got("authority", "public_alert_ended", 40) or {"data": {"public_alert": {}}})
          ["data"]["public_alert"].get("end_reason") == "the ambulance has passed")
    check("the hospital is told: 10 minutes away", bool(p.got("receiver2", "ambulance_near", 60, within=10)))
    check("the hospital is told: 5 minutes away", bool(p.got("receiver2", "ambulance_near", 60, within=5)))
    end = time.monotonic() + 40
    while time.monotonic() < end and call("driver", "GET", case_path, case=case)["eta"]["distance_m"] > 200:
        time.sleep(0.5)
    call("driver", "POST", "/api/demo/cases/{case}/drive", {"action": "stop"}, case=case)
    steps("reached_hospital")
    check("the hospital is told that it arrived", bool(p.got("receiver2", "ambulance_arrived")))
    check("the emergency is over for the authority", bool(p.got("authority", "emergency_ended")))
    if database:
        check("the raw track exists while the case is open", tracks(database, case) > 5)

    print("9. Handover and times")
    steps("handover_done")
    check("tapping handover twice changes nothing", steps("handover_done")["repeated"] is True)
    check("the case is closed for everybody", all(p.got(u, "case_closed") for u in ("sender", "receiver2", "dispatcher", "driver")))
    if database:
        check("the raw track is deleted", tracks(database, case) == 0)
    call("driver", "POST", "/api/cases/{case}/position", {"lat": 28.57, "lon": 77.24}, 409, case=case)
    line = call("sender", "GET", "/api/cases/{case}/timeline", case=case)
    names = [s["step"] for s in line["steps"]]
    check("every step is saved once", all(names.count(s) == 1 for s in ("accepted", "started", "reached_patient", "patient_on_board", "on_the_way",
                                                                       "reached_hospital", "handover_done")), str(names))
    print("       minutes (SIMULATED, sped up): " + ", ".join(f"{k} {v}" for k, v in line["minutes"].items()) + f"; slowest: {line['slowest']}")
    audit = call("sender", "GET", "/api/cases/{case}/audit", case=case)["entries"]
    check("who did what is kept", {"sender", "receiver", "receiver2", "dispatcher", "driver"} <= {a["actor"] for a in audit})
    averages = call("sender", "GET", "/api/times")
    check("averages are given and no time saved is claimed", averages["simulated"]["cases"] >= 1 and averages["time_saved"] is None)
    free = {a["id"]: a["free"] for a in call("dispatcher", "GET", "/api/ambulances")["ambulances"]}
    check("the ambulance is free again", free["AMB-01"])
    missed = call("driver", "GET", "/api/events", query={"after": 0})["events"]
    check("missed events can be fetched again", missed[0]["type"] == "job_assigned" and missed[-1]["type"] == "case_closed")
    call("sender", "GET", "/api/cases", query={"status": "closed"})
    call("sender", "GET", case_path, case=case)


def tracks(database, case):
    import sqlite3

    db = sqlite3.connect(database)
    try:
        return db.execute("SELECT COUNT(*) FROM wf_track WHERE case_id=?", (case,)).fetchone()[0]
    finally:
        db.close()


def save_examples(p):
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    calls = json.loads((EXAMPLES / "calls.json").read_text(encoding="utf-8")) if (EXAMPLES / "calls.json").exists() else {}
    for name, kept in p.calls.items():
        if name.endswith("/from-note"):  # this run has the AI on or off: keep the other answers of an earlier run
            have = {k["response"].get("ai") for k in kept}
            kept = sorted(kept + [c for c in calls.get(name, []) if c["response"].get("ai") not in have],
                          key=lambda c: ["ready", "loading", "off", None].index(c["response"].get("ai")))
        calls[name] = kept
    dump = lambda file, what: (EXAMPLES / file).write_text(json.dumps(what, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("calls.json", dict(sorted(calls.items())))
    events = {}
    for user, heard in p.heard.items():
        for e in heard:
            kept = events.setdefault(e["type"], {"sent_to": [], "example": e})
            role = {"sender2": "sender", "receiver2": "receiver"}.get(user, user)
            if role not in kept["sent_to"]:
                kept["sent_to"].append(role)
    dump("events.json", events)
    for name, kept in calls.items():  # one small file for each good answer, to stand in for the server
        good = next((c["response"] for c in kept if c["status"] < 400), None)
        dump(re.sub(r"[^a-z0-9]+", "_", name.lower().replace("/api", "")).strip("_") + ".json", good)
    for user in ("sender", "dispatcher", "driver", "receiver2"):
        dump(f"case_for_{user.rstrip('2')}.json", p.views[user])
    print(f"examples written to {EXAMPLES.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--save-examples", action="store_true")
    parser.add_argument("--ai", action="store_true")
    args = parser.parse_args()
    if not args.ai:
        os.environ["RAAHI_AI"] = "off"
    import uvicorn

    import api_run

    begun = time.monotonic()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        database = Path(folder) / "workflow.db"
        print("SIMULATED transfer. Loading the map...", flush=True)
        app, _ = api_run.build(database, {"hospital_answer_s": 3, "eta_refresh_s": 1})
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started:
            time.sleep(0.05)
        p = People(f"http://127.0.0.1:{port}", api_run.demo_passwords())
        if args.ai:
            read_note(p)
        p.listen()
        p.views = {}
        watch(p)
        workflow(p, database)
        if args.save_examples:
            save_examples(p)
        server.should_exit = True
        thread.join(10)
    print(f"\n{'ALL STEPS WORKED' if not problems else f'{len(problems)} PROBLEM(S): ' + '; '.join(problems)} ({time.monotonic() - begun:.0f} s). "
          "This is one run of the workflow, not a full test.")
    sys.exit(bool(problems))


def watch(p):
    """Keeps how each user sees the case while the ambulance is on its way."""
    plain = p.call

    def call(user, method, path, body=None, expect=200, query=None, **ids):
        out = plain(user, method, path, body, expect, query, **ids)
        if path == "/api/cases/{case}/gate":
            for who in ("sender", "dispatcher", "driver", "receiver2"):
                p.views[who] = plain(who, "GET", "/api/cases/{case}", case=ids["case"])
        return out

    p.call = call


def read_note(p):
    print("0. The AI model reads a note")
    end = time.monotonic() + 240
    while time.monotonic() < end:
        note = p.call("sender", "POST", "/api/referrals/from-note", {"text": NOTE})
        if note["ai"] != "loading":
            break
        time.sleep(7)  # no faster than the limit of 10 notes a minute
    check("the note was read", note["ai"] == "ready", str(note))
    for name, field in (note["fields"] or {}).items():
        print(f"       {name}: {field['value']}")


if __name__ == "__main__":
    main()

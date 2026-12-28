"""Write the parts of frontend/handoff/ that come from the code: openapi.json, types.ts, API.md, EVENTS.md, examples/.

    .venv\\Scripts\\python.exe backend\\scripts\\run_workflow.py --scenario normal --save-examples    # first: also forgot and basic
    .venv\\Scripts\\python.exe backend\\scripts\\make_handoff.py
"""
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import workflow_api  # noqa: E402
from api_app import create_app  # noqa: E402
from workflow_text import EVENTS, URGENT  # noqa: E402

OUT = ROOT.parent / "frontend" / "handoff"
PARTS = ROOT / "data" / "handoff_parts"
S, A, D, R, P = "sending_hospital", "ambulance_service", "driver", "receiving_hospital", "authority"

# path -> what it does, in simple English, and its own errors
ABOUT = {
    "POST /api/login": ("Sign in. Keep the `token` and send it with every other call. It lasts 12 hours.",
                        ["401: wrong name or password", "429: 5 wrong tries; wait a minute"]),
    "GET /api/me": ("Who is signed in, and which hospital or ambulance they belong to.", []),
    "GET /api/options": ("All choices for the forms and buttons, with English and Hindi labels. Load it once after sign in. "
                         "`sample_referrals` can fill the form in a demo.", []),
    "GET /api/ai": ("Is the AI note helper on? `idle` means that it loads the first time it is used.", []),
    "POST /api/referrals/from-note": (
        "Turn a typed note into form fields. Nothing is saved or sent. **Always look at `ai`:** `ready` gives `fields`; `loading` means try "
        "again in 10 seconds (the first load takes about a minute); `off` means fill in the form by hand. Show every filled field as "
        "\"Filled by AI\". `\"unknown\"` means that the note does not say: leave that field empty. Staff must choose the priority and the "
        "hospital themselves. Each field has `check`: `sure` (the note plainly says so) or `please_check`, with `why`: `medical` (what the patient needs is never `sure`, not even when nothing was found), `not_found` (the AI found nothing: the note may still say it), `not_in_note` (the AI's words are not in the note, so they were left out), `unclear`, or `orders_in_note` (the note seems to give the AI orders). `sure` comes from simple rules and **does not mean correct**: staff check every field. A reading can take 10 seconds or more, so wait at least 45 seconds before giving up.",
        ["422: empty, or over 600 characters", "429: more than 10 notes in a minute"]),
    "POST /api/referrals/note-readings": (
        "**Use this one for the form.** The same reading, but it answers at once with `ai: \"reading\"` and an `id`, so that staff can fill in the form meanwhile. "
        "`typed` lists the fields that staff have already touched. Then ask once a second with `GET /api/referrals/note-readings/{reading_id}`. "
        "With `loading` or `off` there is no `id`: the same meaning as in `from-note`. Nothing is saved or sent.",
        ["422: empty, over 600 characters, or an unknown name in `typed`", "429: more than 10 notes in a minute, both ways of reading together"]),
    "GET /api/referrals/note-readings/{reading_id}": (
        "How far the reading is. Send every field that staff have touched, each time: `?typed=reason&typed=needs`. `reading`: show \"AI is reading\" and `seconds`. "
        "`ready`: `fields` holds only fields that nobody has touched; `not_filled` holds what the AI found for the others. **Never fill in `not_filled`**: show it beside the field, "
        "because it may name a ventilator that the person missed. `off`: the AI failed or took too long, go on by hand. One reading stops after 20 seconds (`limit_s`), but it may first wait as long "
        "for another user's note; after 45 seconds the answer is always `off`. Kept in memory for 2 minutes, only for the user who started it. When `needs` is typed, `other_need` counts as typed too.",
        ["404: no such reading, older than 2 minutes, or the server was started again: go on by hand"]),
    "POST /api/hospitals/shortlist": ("Hospitals that have what is needed come first, then the shortest estimated time. Hospitals that lack "
                                      "something follow, with `missing`. Never choose one for the user. Give `case_id` when choosing again after a decline.", []),
    "POST /api/cases": (
        "Send the referral. The hospital and the ambulance service are told at the same moment. The server makes the `patient_code`: show it, so "
        "that staff can write it on the patient's file. Make a `request_id` when the form opens (for example `crypto.randomUUID()`), so that a "
        "double tap cannot send two. Put the names of AI-filled fields in `ai_filled`.",
        ["422: `staff_confirmed` is not true, a field is missing, or a text seems to hold a phone number, name, address or ID"]),
    "GET /api/cases": ("Your cases, newest first: every running case, and the newest 200 finished ones. `?status=open`, `closed` or `cancelled`.", []),
    "GET /api/cases/{case_id}": ("One case, with only what your role may see. Fields you may not see are missing. `next_action` says what this user "
                                 "should do now. See the `case_for_*.json` examples.", ["404: not your case (also after your hospital declined it)"]),
    "POST /api/cases/{case_id}/answer": ("Accept, accept with limits (needs `limits`) or decline (needs `reason`). After a decline the hospital no longer sees the case.",
                                         ["409: the ambulance is already there", "422: reason or limits missing"]),
    "POST /api/cases/{case_id}/hospital": ("Choose another hospital. The driver, the ambulance service and both hospitals are told at once. "
                                           "`reason` is needed only if the present hospital has not declined.",
                                           ["409: that hospital declined already, or the ambulance has arrived"]),
    "POST /api/cases/{case_id}/cancel": ("Cancel the transfer, with a reason. The ambulance is free again. Also possible after the hospital said that the patient "
                                         "has not arrived, to end that case by hand.", ["409: already closed or cancelled, handed over, or the hospital has confirmed the patient"]),
    "GET /api/ambulances": ("All ambulances, free or busy.", []),
    "GET /api/cases/{case_id}/ambulances": ("Free ambulances for this case: right type first, then nearest. `warnings` says what does not fit. Of more than 3 of one type, those farther away have a rougher estimate (`method`: `straight_line`).", []),
    "POST /api/cases/{case_id}/assign": ("Give the job to an ambulance. To replace one, call it again with another `ambulance_id` and a `reason`: "
                                         "the steps start again for the new driver. **Basic ambulance for an advanced case** (`right_type: false`): allowed, but ask the user "
                                         "to confirm with a short reason and send it as `basic_reason`. Both hospitals are told which equipment is missing.",
                                         ["409: that ambulance already has a job. Load the list again", "422: replacing without a `reason`",
                                          "422 with `detail.needs_field` = `basic_reason`: confirm the basic ambulance with a reason and send again"]),
    "POST /api/cases/{case_id}/help/seen": ("Tell the driver that the call for help was seen.", ["409: nobody asked for help"]),
    "POST /api/cases/{case_id}/free-ambulance": ("The hospital has confirmed the patient, but the driver has not tapped \"Handover done\". 10 minutes after the hospital's tap (`driver_late_s` in "
                                                 "`/api/options`) the ambulance service may free the ambulance, with a short reason. Call the crew first: the server never frees it by itself, because they "
                                                 "may still be busy. It closes the case. Who did it and why is saved in `release`. A second tap is safe.",
                                                 ["409: the hospital has not confirmed, the 10 minutes are not over, or the driver has tapped", "422: no reason, or it seems to hold a phone number, name, address or ID"]),
    "POST /api/cases/{case_id}/steps": ("The driver's main button. Send `next_step` from the case. Order: accepted, started, reached_patient, "
                                        "patient_on_board, on_the_way, reached_hospital, handover_done. A second tap is safe: it gives `\"repeated\": true`. "
                                        "After `handover_done` the trip is over: the ambulance is free, the location track is deleted, and the case is "
                                        "`waiting_for_confirmation` until the hospital taps \"Patient received\".",
                                        ["409: wrong order. `detail.next_step` says what comes next"]),
    "POST /api/cases/{case_id}/equipment-check": ("What is on board. Use `equipment_needed` from the case. It only warns: never block the Start button.", []),
    "POST /api/cases/{case_id}/help": ("One tap: \"Need help\". Send `{}` or a kind.", []),
    "GET /api/cases/{case_id}/navigation": ("A normal Google Maps link: open it with `window.open(url)`. It leads to the patient first, and to the hospital "
                                            "after \"reached_patient\". Ask again after `hospital_changed`.",
                                            ["409: the hospital declined and no new one is chosen yet, or the ambulance has arrived"]),
    "POST /api/cases/{case_id}/position": ("Where the ambulance is. Send it every 3 to 5 seconds between \"accepted\" and \"reached_hospital\". **Always send `age_s`**, the seconds since the phone measured it: `(Date.now() - position.timestamp) / 1000`. Without it an old position would be shown as new. `seq` must rise for the whole trip, also after the page is loaded again: use `position.timestamp`, never a counter that starts at 1. `ignored` in the answer says that this position was not used: `older` than the last one, or a `jump` that no vehicle can make (believed as soon as a second one agrees). Nothing to do then. After a time without a connection send only the newest position.",
                                           ["409: before accepting or after arriving", "422: far outside the city"]),
    "POST /api/cases/{case_id}/checklist/{item_id}": ("Change one item. `item_id` is the `id` in `checklist`.", ["409: accept the patient first"]),
    "POST /api/cases/{case_id}/gate": ("Say which gate to use. This also marks `entry_gate` as ready.", ["409: accept the patient first"]),
    "POST /api/cases/{case_id}/received": ("The hospital's tap: \"Patient received\". Send no body. It closes the case. It also works a little early, once the driver has tapped "
                                           "\"Reached hospital\"; the location track is deleted at once, and the case closes at the driver's tap (or see `free-ambulance`). After the case closed by itself, it still works: the case stays "
                                           "`closed_unconfirmed`, and `confirmation.state` becomes `confirmed_late`.", ["409: the ambulance has not reached the hospital, or the case was cancelled"]),
    "POST /api/cases/{case_id}/not-arrived": ("The hospital says that the patient is not there, though the driver tapped \"Handover done\". The case stays open (or opens again), and the "
                                              "ambulance service and the sending hospital are alerted at once. It then waits until the hospital taps \"Patient received\" or the "
                                              "sender cancels it. `note` is optional: `{}` is enough.", ["409: no handover was reported, or the hospital has already confirmed"]),
    "GET /api/cases/{case_id}/timeline": ("Every saved step, the minutes of each part, and the slowest part. `handover` holds both taps: show both times. The patient transfer (`total_minutes`) ends at the first of the two; the wait for the other tap is shown apart, as `hospital_confirms` or `driver_finishes`. Never show \"time saved\": we have no real "
                                          "numbers from before.", []),
    "GET /api/cases/{case_id}/audit": ("Who did what and when. The sending hospital sees everything; others see what their own side did.", []),
    "GET /api/times": ("Average minutes over your finished cases. SIMULATED and real cases are kept apart.", []),
    "GET /api/alerts": ("Emergencies for the traffic police. `?open_only=false` also gives the finished ones. No patient details.", []),
    "GET /api/alerts/{alert_id}": ("One emergency, with the ambulance's position and arrival estimate.", ["404: no such alert"]),
    "POST /api/alerts/{alert_id}/action": ("`acknowledge`; `clearing` (\"we are clearing the way\"); `approve_public`; `pause_public`; `resume_public`; "
                                           "`stop_public`. **One approval covers the whole trip.** The server then warns one small area ahead of the ambulance's real position and moves the "
                                           "same alert on as it drives. It waits while the ambulance stands still or its direction is unclear, and never warns the same place twice in one trip, "
                                           "so after approving or resuming it can take a while until an area starts. `public_approval.state` is `not_approved`, `approved`, `paused`, `stopped`, or `needs_approval`: the destination changed, so ask again. "
                                           "`public` lists the alerts, the newest last; at most one is `active`, and there may be none for a while. Its `text` is what the "
                                           "phone preview shows and speaks. **Always label it SIMULATED.**",
                                           ["409: nothing is approved to pause or stop, a new destination is still being chosen, or the emergency is over"]),
    "GET /api/events": ("Events you missed, oldest first, at most 200: ask again with the last `id` until the list is empty. `after` is the last `id` you have. Moves of a public alert (`public_alert_moved`) are deleted when its emergency ends.", []),
    "POST /api/demo/cases/{case_id}/drive": ("**Demo only.** Moves a SIMULATED ambulance by itself. `speed` 1 to 30 times normal. With `auto_steps: true` it also "
                                             "taps the driver's buttons, so the whole journey plays without a driver screen. It stops if the server restarts.",
                                             ["403: demo mode is off", "409: no ambulance assigned"]),
}

SENT = {  # event -> (to, when)
    "referral_received": ([S, R, A], "a referral is sent. After a hospital change, only the new hospital gets it"),
    "hospital_reminder": ([R], "the hospital has not answered in 2 minutes (setting), and again every 2 minutes, at most 5 times"),
    "hospital_no_answer": ([S], "together with each reminder"),
    "hospital_accepted": ([S, A, D], "the hospital accepts"),
    "hospital_accepted_with_limits": ([S, A, D], "the hospital accepts with limits. Read them in `hospital_answer.limits`"),
    "hospital_declined": ([S, A, D], "the hospital declines"),
    "hospital_changed": ([D, A, S], "the sender chooses another hospital. **The driver's screen must speak this at once** and ask for a new map link"),
    "request_withdrawn": ([R], "the sender moved the patient to another hospital. Take the case off the screen"),
    "job_assigned": ([D], "an ambulance is assigned. Sound and voice"),
    "job_withdrawn": ([D], "another ambulance took over. Take the case off the screen"),
    "ambulance_assigned": ([S, R, A], "an ambulance is assigned"),
    "step_done": ([S, R, A, D], "the driver taps a step. `data.step` says which"),
    "equipment_warning": ([A], "the equipment check found something missing"),
    "help_needed": ([A, S], "the driver taps \"Need help\""),
    "help_seen": ([D], "the ambulance service saw the call for help"),
    "ambulance_left": ([R, S], "the ambulance leaves for the hospital"),
    "ambulance_near": ([R, S], "the estimate falls to 10, then 5 minutes: `data.within`. A short trip sends only the 5"),
    "ambulance_arrived": ([R, S], "the driver taps \"Reached hospital\""),
    "readiness_changed": ([D, S, R], "a checklist item changes and something is still missing: `data.missing`"),
    "hospital_ready": ([D, S, R], "everything on the checklist is ready"),
    "emergency_started": ([P], "a critical patient is on board. The authority gets this before anybody else. No patient details"),
    "emergency_updated": ([P], "the hospital changed, so the route did too"),
    "emergency_ended": ([P], "the ambulance arrived, the case was cancelled, or the ambulance was replaced"),
    "authority_acknowledged": ([D, A], "the authority acknowledges"),
    "authority_clearing": ([D, A], "the authority says that it is clearing the way"),
    "public_alerts_changed": ([P, A], "the authority approves, pauses, resumes or stops the public alerts: `data.state`"),
    "public_approval_needed": ([P], "the destination changed after the approval. Nothing goes out until the authority approves again"),
    "public_alert_started": ([P, A, D], "a small area ahead is warned. Usually once or twice in a trip. SIMULATED: nobody is called or messaged"),
    "public_alert_moved": ([P, A, D], "the same alert (same `id`) is now a little farther on: replace its `area`, `road` and `text` without a sound or a new message. The authority gets every move, the others only when the road changes"),
    "public_alert_ended": ([P, A, D], "the area is over: `data.public_alert.end_reason` says why (the emergency is over, passed, went another way, already warned in this trip, paused, stopped, destination changed, position lost, not moved for too long)"),
    "basic_ambulance_assigned": ([S, R], "a basic ambulance is coming though an advanced one was asked for. `data.missing_equipment`"),
    "handover_reminder": ([R], "the hospital has not confirmed 5 minutes after the driver's \"Handover done\" (setting), and again every 5 minutes"),
    "driver_handover_reminder": ([D], "the hospital has confirmed, but the driver has not tapped \"Handover done\" for 5 minutes (setting). Once"),
    "ambulance_still_busy": ([A], "the same after 10 minutes (setting). Once. From now on `free-ambulance` works"),
    "ambulance_freed": ([D, A], "the ambulance service freed the ambulance. `case_closed` follows"),
    "patient_received": ([S, A, R], "the hospital taps \"Patient received\""),
    "patient_not_arrived": ([A, S, R], "the hospital says that the patient has not arrived. **Show this very clearly**"),
    "case_closed": ([S, R, A, D], "both the driver and the hospital have tapped, or the hospital has and the ambulance service freed the ambulance"),
    "case_closed_unconfirmed": ([S, R, A, D], "the hospital has not confirmed for 30 minutes (setting)"),
    "case_cancelled": ([S, R, A, D], "the sender cancels"),
}


def app():
    return create_app(None, lambda a, user: workflow_api.add(a, SimpleNamespace(service=None), user))


def routes(made):
    """"METHOD /path" -> roles, or None for no sign in."""
    out = {}
    for r in made.routes:
        if getattr(r, "path", "").startswith("/api/") and getattr(r, "methods", None):
            roles = [d.call.roles for d in r.dependant.dependencies if hasattr(d.call, "roles")]
            out[f"{next(iter(r.methods))} {r.path}"] = roles[0] if roles else None
    return out


def typescript(schemas):
    def kind(s):
        if "$ref" in s:
            return s["$ref"].split("/")[-1]
        if "const" in s:
            return json.dumps(s["const"])
        if "enum" in s:
            return " | ".join(json.dumps(v) for v in s["enum"])
        if "anyOf" in s:
            return " | ".join(dict.fromkeys(kind(x) for x in s["anyOf"]))
        if s.get("type") == "array":
            inner = kind(s["items"])
            return f"({inner})[]" if "|" in inner else f"{inner}[]"
        if s.get("type") == "object" or "additionalProperties" in s:
            extra = s.get("additionalProperties")
            key = " | ".join(json.dumps(v) for v in s["propertyNames"]["enum"]) if "enum" in s.get("propertyNames", {}) else None
            value = kind(extra) if isinstance(extra, dict) and extra else "unknown"
            return f"Partial<Record<{key}, {value}>>" if key else f"Record<string, {value}>"
        return {"string": "string", "integer": "number", "number": "number", "boolean": "boolean", "null": "null"}.get(s.get("type"), "unknown")

    out = ["// Made by backend/scripts/make_handoff.py from the backend. Do not edit by hand.",
           "// A field with ? may be missing: your role may not see it, or it does not apply.", ""]
    for name, s in sorted(schemas.items()):
        if name in ("ValidationError", "HTTPValidationError"):
            continue
        if "properties" not in s:
            out.append(f"export type {name} = {kind(s)};\n")
            continue
        if s.get("description"):
            out.append(f"/** {' '.join(s['description'].split())} */")
        out.append(f"export interface {name} {{")
        for key, value in s["properties"].items():
            note = f" // {value['description']}" if value.get("description") else ""
            out.append(f"  {key}{'' if key in s.get('required', []) else '?'}: {kind(value)};{note}")
        out.append("}\n")
    names = " | ".join(json.dumps(n) for n in SENT)
    out += [f"export type EventType = {names};\n", "/** What /api/live sends. */",
            'export type LiveMessage =\n  | { type: "hello"; last_id: number }\n  | { type: "ping" }\n'
            '  | { type: "presence"; drivers: Record<string, string> }\n'
            '  | { type: "position"; case_id?: string; alert_id?: string; position: PositionInfo | null; eta: Estimate | null }\n'
            '  | (Omit<LiveEvent, "type"> & { type: EventType });\n']
    return "\n".join(out)


def block(value, limit=70):
    text = json.dumps(value, ensure_ascii=False, indent=2).split("\n")
    more = ["  ... (shortened; the whole answer is in examples/)"] if len(text) > limit else []
    return "\n".join(["```json", *text[:limit], *more, "```"])


def api_md(made, calls):
    calls = {re.sub(r"\{\w+\}", "{}", k): v for k, v in calls.items()}
    out = ["# API", "", "Made by `backend/scripts/make_handoff.py`. The examples are real answers from one SIMULATED run.", "",
           "## Rules for every call", "",
           "- Address: `http://127.0.0.1:8000`. Everything new starts with `/api`. Other addresses belong to the old app: do not use them.",
           "- Send JSON, with `Content-Type: application/json`. Send `Authorization: Bearer <token>` with every call except login.",
           "- A misspelt or extra field is refused (422), so that nothing gets lost quietly.",
           "- Times are UTC, like `2026-12-27T08:15:00+00:00`. `new Date(text)` shows them in local time.",
           "- Texts for people come as `{\"en\": ..., \"hi\": ...}`. **The Hindi has not been checked by a person.**",
           "- `eta` is an **estimate, not validated for ambulances**. Always show the word \"estimate\", and the range `minutes_low` to `minutes_high`.",
           "- `simulated: true` must be shown as SIMULATED.", "- Beside every field that a person types in, show the text from `text_help` in `/api/options`: \"Do not type the patient's name, phone number or address.\"",
           "- After every change the server answers with the whole new case, so you can show that at once.", "",
           "## Errors", "", "An error looks like `{\"detail\": ...}`. `detail` is one of:", "",
           "- a text in English: show it, or your own words;", "- an object with `message` and more: `next_step` (409 from `/steps`), or `needs_field` and `missing_equipment` (422 from `/assign`);",
           "- a list (422, wrong fields): each entry has `type`, `loc` (which field) and `msg`. What was typed is never repeated, because it may be about a patient.", "",
           "| code | meaning |", "|---|---|", "| 401 | not signed in, or the token is over 12 hours old: go to sign in |",
           "| 403 | this role may not do that |", "| 404 | no such case, or it is not yours |", "| 409 | not possible now. Load the case again |",
           "| 422 | something in the form is wrong |", "| 429 | too many tries; wait a minute |", "| 413 | more than 16 KB was sent |", "",
           "## All endpoints", "", "| call | who |", "|---|---|"]
    found = routes(made)
    assert set(found) == set(ABOUT), set(found) ^ set(ABOUT)
    who = lambda k: ", ".join(found[k]) if found[k] else "anybody"
    out += [f"| [`{k}`](#{re.sub(r'[^a-z0-9 _-]', '', k.lower()).replace(' ', '-')}) | {who(k)} |" for k in ABOUT]
    out += ["| `WS /api/live` | all five; see [EVENTS.md](EVENTS.md) |", ""]
    for k, (text, errors) in ABOUT.items():
        out += [f"## {k}", "", f"**Who:** {who(k)}", "", text, ""]
        kept = calls.get(re.sub(r"\{\w+\}", "{}", k), [])
        good, bad = [c for c in kept if c["status"] < 400], [c for c in kept if c["status"] >= 400]
        assert good, f"no example of {k}: run backend/scripts/run_workflow.py --save-examples for each scenario"
        for c in good:
            if c["request"] is not None:
                out += [f"Send (as `{c['user']}`):", "", block(c["request"]), ""]
            out += [f"Comes back ({c['status']}):", "", block(c["response"], 45 if len(good) == 1 else 30), ""]
        if errors:
            out += ["Errors:", "", *(f"- {e}" for e in errors), ""]
        for c in bad[:3]:
            out += [f"Example of an error ({c['status']}), after sending " + (f"`{json.dumps(c['request'], ensure_ascii=False)[:160]}`" if c["request"] else "this")
                    + f" as `{c['user']}`:", "", block(c["response"]), ""]
    return "\n".join(out)


def events_md(events):
    assert set(SENT) == set(EVENTS), set(SENT) ^ set(EVENTS)
    short = {S: "sender", A: "dispatcher", D: "driver", R: "receiver", P: "authority"}
    for kind, seen in events.items():
        if kind in SENT:
            assert set(seen["sent_to"]) <= {short[r] for r in SENT[kind][0]}, (kind, seen["sent_to"])
    out = ["# Live events", "", "Made by `backend/scripts/make_handoff.py`. Examples are from one SIMULATED run.", "", "## Connect", "", "```ts",
           'const ws = new WebSocket("ws://127.0.0.1:8000/api/live");',
           "ws.onopen = () => ws.send(JSON.stringify({ token, after: lastId })); // lastId: the newest event id you have; leave it out the first time",
           "ws.onmessage = (m) => { const e: LiveMessage = JSON.parse(m.data); /* ... */ };", "```", "",
           "1. The first answer is `hello`. Then only new events come (or all after `after`). **Those that happened while you were away have `missed: true`: show them, but make one sound at most for all of them together.**",
           "2. A `ping` comes every 5 seconds. Nothing for 12 seconds means that the connection is lost: say so on the screen and connect again with `after`.",
           "3. If the server closes with code 1008, the token is no longer good: go to sign in. With 1011, or any other loss, wait a second or two and connect again with `after`.",
           "4. **After any event with a `case_id`, load the case again** (`GET /api/cases/{case_id}`). Events say that something changed; the case says how things are now. "
           "A 404 means that the case is no longer yours. If several events come together, load it once.",
           "5. `urgent: true` needs a sound. Speak `text.en` or `text.hi` with the browser's own voice (`speechSynthesis`).",
           "6. Events for the authority have no `case_id`, only `data.alert_id`: load `GET /api/alerts/{alert_id}`.",
           "7. **Never show an old position as live.** When `position.stale` is true, show it in grey with its age (\"last seen 5 minutes ago\"), count `age_s` up yourself, and mark the arrival time as not "
           "live (`eta.live_position` is false).", "",
           "## All events", "", "| event | who gets it | when | urgent |", "|---|---|---|---|"]
    out += [f"| `{k}` | {', '.join(to)} | {when} | {'yes' if k in URGENT else ''} |" for k, (to, when) in SENT.items()]
    out += ["| `position` | everybody on the case, and the authority | at most once a second while new positions come in; once a minute while the last one is old (`position.stale`), so that its age stays right on the screen | |", "| `hello`, `ping` | everybody | see above | |", "",
            "`position` is not kept: it is not in `GET /api/events` and has no `id`. The authority gets `alert_id` in place of `case_id`.", "", "## Examples", ""]
    for k in ["hello", "ping", "position", *SENT]:
        out += [f"### {k}", ""]
        if k in events:
            out += [block(events[k]["example"]), ""]
        else:
            text = {lang: EVENTS[k][lang] for lang in ("en", "hi")}
            out += ["This one did not occur in the example run. It has the same fields as the others; the text is made from:", "", block(text), ""]
    return "\n".join(out)


def examples():
    """The kept answers of the three scenarios put together, and written as small files that can stand in for the server."""
    parts = {}
    for name in ("normal", "forgot", "basic"):
        text = (PARTS / f"{name}.json").read_text(encoding="utf-8").replace("Zeta-marker: on oxygen", "On oxygen")
        parts[name] = json.loads(text)
    calls, events = parts["normal"]["calls"], {}
    old = json.loads((OUT / "examples" / "calls.json").read_text(encoding="utf-8")) if (OUT / "examples" / "calls.json").exists() else {}
    for note in ("POST /api/referrals/from-note", "POST /api/referrals/note-readings", "GET /api/referrals/note-readings/{reading}"):
        mine = calls.get(note, [])
        have = {c["response"].get("ai") for c in mine}
        calls[note] = sorted(mine + [c for c in old.get(note, []) if c["response"].get("ai") not in have],  # the AI is off in most runs
                             key=lambda c: ["reading", "ready", "loading", "off", None].index(c["response"].get("ai")))
    for name in ("forgot", "basic"):
        for call, more in parts[name]["calls"].items():
            mine = calls.setdefault(call, [])
            new = not any(c["status"] < 400 for c in mine)
            mine += [c for c in more if new and c["status"] < 400 or c["status"] >= 400 and c["response"] not in [m["response"] for m in mine]
                     or c["status"] < 400 and (c["request"] or {}).get("basic_reason")]
    for part in parts.values():
        for kind, seen in part["events"].items():
            known = events.setdefault(kind, seen)
            known["sent_to"] += [u for u in seen["sent_to"] if u not in known["sent_to"]]
    folder = OUT / "examples"
    folder.mkdir(parents=True, exist_ok=True)
    dump = lambda file, what: (folder / file).write_text(json.dumps(what, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("calls.json", dict(sorted(calls.items())))
    dump("events.json", events)
    for name, kept in calls.items():
        good = next((c["response"] for c in kept if c["status"] < 400), None)
        dump(re.sub(r"[^a-z0-9]+", "_", name.lower().replace("/api", "")).strip("_") + ".json", good)
    for user, view in parts["normal"]["views"].items():
        dump(f"case_for_{user.rstrip('2')}.json", view)
    late = parts["forgot"]["calls"]
    dump("case_waiting_for_confirmation.json", late["GET /api/cases/{case}"][0]["response"])
    dump("case_patient_not_arrived.json", late["POST /api/cases/{case}/not-arrived"][0]["response"])
    dump("case_closed_unconfirmed.json", late["POST /api/cases/{case}/received"][0]["response"])
    dump("case_ambulance_freed.json", late["POST /api/cases/{case}/free-ambulance"][-1]["response"])
    assert "Zeta" not in json.dumps(calls) and "waiting_for_confirmation" in json.dumps(late["GET /api/cases/{case}"][0]["response"]["status"])
    return calls, events


def openapi(made):
    """What the server says about itself, without the old app, and with our words."""
    whole = json.loads(json.dumps(made.openapi()))
    whole["info"] = {"title": "Raahi.ai transfer API", "version": "1.6.0", "description": "See API.md. A prototype, not for real emergencies."}
    whole["paths"] = {k: v for k, v in whole["paths"].items() if k.startswith("/api/")}
    used, new = set(), set(re.findall(r"#/components/schemas/(\w+)", json.dumps(whole["paths"]))) | {"PositionInfo", "Estimate", "LiveEvent"}
    while new - used:
        name = (new - used).pop()
        used.add(name)
        new |= set(re.findall(r"#/components/schemas/(\w+)", json.dumps(whole["components"]["schemas"][name])))
    whole["components"]["schemas"] = {k: v for k, v in whole["components"]["schemas"].items() if k in used}
    whole["components"]["securitySchemes"] = {"token": {"type": "http", "scheme": "bearer"}}
    for path, methods in whole["paths"].items():
        for method, about in methods.items():
            key = f"{method.upper()} {path}"
            about["summary"], about["description"] = ABOUT[key][0].split(". ")[0].rstrip(".") + ".", ABOUT[key][0]
            about["parameters"] = [p for p in about.get("parameters", []) if p["name"] != "authorization"]
            if path != "/api/login":
                about["security"] = [{"token": []}]
    return whole


def main():
    made = app()
    calls, events = examples()
    whole = openapi(made)
    for name, text in (("openapi.json", json.dumps(whole, ensure_ascii=False, indent=1) + "\n"), ("types.ts", typescript(whole["components"]["schemas"])),
                       ("API.md", api_md(made, calls)), ("EVENTS.md", events_md(events))):
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text) // 1024 + 1} KB")


if __name__ == "__main__":
    main()

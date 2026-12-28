"""Every rule of a patient transfer, from the referral to the handover. The web layer (workflow_api.py) only calls this.

A patient is a code, an age group and the medical facts needed: never a name, phone number, address or ID.
Public alerts are SIMULATED (alert_sender.py). Arrival times are estimates, not validated for ambulances.
"""
import copy
import re
import secrets
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import urlencode

from shapely.geometry import Point

import alert_area
import arrival
import workflow_text as words
from alert_sender import SimulatedSender
from api_service import Refused
from workflow_store import Taken

OPEN, CLOSED, CANCELLED = "open", "closed", "cancelled"
CONFIRMING, UNCONFIRMED = "waiting_for_confirmation", "closed_unconfirmed"  # after the driver's tap; and if the hospital never taps
SAID = {CLOSED: "closed", CANCELLED: "cancelled", CONFIRMING: "waiting for the hospital to confirm", UNCONFIRMED: "closed, not confirmed by hospital"}
WAITING, ACCEPTED, LIMITED, DECLINED = "waiting", "accepted", "accepted_with_limits", "declined"
STEPS = words.STEP_ORDER
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I/L
# what the crew should have for a need; anything missing only warns
FOR_NEED = {"ventilator": ["ventilator"], "oxygen": ["oxygen"], "icu_bed": ["monitor", "oxygen"], "cath_lab": ["monitor"],
            "blood": ["blood_box"]}
PARTS = [  # (name, from, to): the minutes of a case. The first two run at the same time, so parts do not add up
    ("waiting_for_hospital", "hospital_asked", "hospital_accepted"), ("waiting_for_ambulance", "referral_sent", "ambulance_assigned"),
    ("driver_accepts", "ambulance_assigned", "accepted"), ("getting_ready_to_go", "accepted", "started"),
    ("driving_to_patient", "started", "reached_patient"), ("loading_patient", "reached_patient", "patient_on_board"),
    ("leaving", "patient_on_board", "on_the_way"), ("travel_to_hospital", "on_the_way", "reached_hospital"),
    ("handover", "reached_hospital", "handed_over"), ("hospital_confirms", "handover_done", "hospital_confirmed"),
    ("driver_finishes", "hospital_confirmed", "ambulance_done")]  # the last two: whichever of the two taps came second
PAPERWORK = {"hospital_confirms", "driver_finishes"}  # minutes after the patient was handed over: shown, but never the "slowest step"
NO_CLAIM = "No time saved is claimed: there are no real 'before' numbers to compare with."
PRIVATE = [  # what must not be typed into a referral. A name without a hint like "Mr" cannot be recognised
    (r"(?:\d[\s\-().]*){7,}|\d{4,}\s*/\s*\d{4,}|\d+/\d+/\d{3,}", "a phone or ID number"), (r"[^\s@]+@[^\s@]+", "an e-mail address"),
    (r"\b(?:patient|pt|patient's|his|her)\s+name\b|\bname\s*(?:is\b|[:=-])|\bnaam\b|नाम", "a patient's name"),
    (r"\b[sd]\s?/\s?o\b|\bw\s?/\s?o\s+(?-i:[A-Z][a-z])", "a relative's name"), (r"\baadha+r\b|\baddress\b|\bh\.?\s?no\.?\s*\d|\bpata\s*[:=-]|आधार कार्ड|पता\s*[:=-]", "an address or ID")]
DAY, MONTH, YEAR = r"(?:0?[1-9]|[12]\d|3[01])", r"(?:0?[1-9]|1[0-2])", r"(?:19|20)\d\d"
# a possible date, standing alone: not a phone number, however many digits it has
DATE = rf"(?<!\d)(?<!\d[-/. )])(?:{DAY}[-/.]{MONTH}[-/.](?:{YEAR}|\d\d)|{YEAR}-{MONTH}-{DAY})(?![-/. ]?\d)"


def private(text):
    """What kind of personal detail a text seems to hold, or None."""
    text = re.sub(DATE, "date", text or "")
    return next((what for pattern, what in PRIVATE if re.search(pattern, text, re.IGNORECASE)), None)


class Change:
    """What one action does to a case, gathered up and saved together."""

    def __init__(self, flow, case, actor, role):
        self.flow, self.case, self.actor, self.role = flow, case, actor, role
        self.at = flow.now().isoformat()
        self.steps, self.events, self.audits, self.alerts, self.more = [], [], [], [], {}

    def step(self, name, attempt=1):
        self.steps.append((attempt, name, self.at, self.actor))

    def note(self, action, reason="", target=None):
        self.audits.append((self.at, self.actor, self.role, action, target or self.case["id"], reason or ""))

    def tell(self, kind, whom, /, text=None, data=None, case=True, **names):
        """whom: any of sending, receiving, service, driver, authority, or an inbox by its full name."""
        event = {"type": kind, "at": self.at, "urgent": kind in words.URGENT, "text": text or words.fill(words.EVENTS[kind], **names),
                 "data": data or {}, "simulated": self.case["simulated"]}
        if case:
            event["case_id"] = self.case["id"]
        boxes = {"sending": f"sending:{self.case['sending']}", "receiving": f"receiving:{self.case['receiving']}",
                 "service": "service", "authority": "authority",
                 "driver": f"driver:{self.case['ambulance']['driver']}" if self.case["ambulance"] else None}
        self.events.append((event, [b for b in (boxes.get(w, w) for w in whom) if b]))

    def save(self):
        self.case["updated_at"] = self.at
        self.flow.store.save(self.case, self.steps, self.events, self.audits, self.alerts, **self.more)


class Workflow:
    def __init__(self, service, store, cfg, demo, sender=None):
        self.service, self.store, self.cfg, self.demo = service, store, cfg, demo
        self.sender = sender or SimulatedSender()
        self.arrivals = arrival.Arrivals(service, cfg)
        self.lock = threading.RLock()
        self.ahead = alert_area.Ahead(service.env, cfg["public_alert"])
        self.guides = {}  # case id -> the last estimate with its path, worked out again when it is old
        self.sims = {}  # case id -> the SIMULATED ambulance being driven
        self.seen = None  # (version of the data, when, every running case and emergency) for `moving`
        self.jumps = {}  # case id -> a position that was too far away to believe, until a second one agrees
        self.help_at = {}
        self.notes = None  # the AI note reader, given by who builds the app
        self.real = bool(cfg.get("operational"))  # live operation: nothing simulated, nothing invented; what is not known is None
        self.capacity = {}  # hospital -> what its staff last said it can take
        self.edges = dict  # gives {hospital: outline} of the verified boundaries; none by default
        self.screens = 0  # open live connections of all screens
        self.watching = {}  # driver -> open live connections of the driver's screen
        if self.real:
            store.set_up(demo)
            self.capacity = store.capacity()
        elif store.empty():
            store.load_demo(demo)

    def now(self):
        return self.service.clock()

    # ---- who may see what -------------------------------------------------------

    def inbox(self, username, role):
        if role in ("sending_hospital", "receiving_hospital"):
            return f"{role.split('_')[0]}:{self.store.org(username)}"
        return {"ambulance_service": "service", "driver": f"driver:{username}", "authority": "authority"}.get(role)

    def me(self, username, role):
        hospital = self.store.hospitals().get(self.store.org(username) or "")
        ambulance = next((a for a in self.store.ambulances().values() if a["driver"] == username), None)
        return {"username": username, "role": role, "hospital": hospital and self._hospital(hospital),
                "ambulance": ambulance and ambulance["id"]}

    def _mine(self, username, role, case_id):
        """The case, if this person has a part in it now. Otherwise it does not exist for them."""
        case = self.store.case(case_id)
        if case and (role == "ambulance_service"
                     or role == "sending_hospital" and case["sending"] == self.store.org(username)
                     or role == "receiving_hospital" and case["receiving"] == self.store.org(username) and case["answer"]["state"] != DECLINED
                     or role == "driver" and (case["ambulance"] or {}).get("driver") == username):
            return case
        raise Refused(404, "no such case")

    def _open(self, username, role, case_id):
        case = self._mine(username, role, case_id)
        if case["status"] != OPEN:
            raise Refused(409, f"this case is {SAID[case['status']]}")
        return case

    @staticmethod
    def _hospital(h):
        return {k: h[k] for k in ("id", "name", "lat", "lon")}

    def view(self, case, role):
        """What this role needs of a case and nothing more."""
        hospitals, r = self.store.hospitals(), case["referral"]
        driver_step = case["driver_step"]
        out = {k: case[k] for k in ("id", "patient_code", "status", "simulated", "created_at", "updated_at", "closed_at",
                                    "cancel_reason", "driver_step", "help", "confirmation")}
        out.update(sending_hospital=self._hospital(hospitals[case["sending"]]),
                   receiving_hospital=self._hospital(hospitals[case["receiving"]]), priority=r["priority"],
                   needs=r["needs"], other_need=r["other_need"], ambulance_type=r["ambulance_type"])
        answer = dict(case["answer"])
        out["hospital_answer"] = answer
        if role in ("sending_hospital", "receiving_hospital"):
            out["referral"] = r
        if role != "driver":
            out["basic_for_advanced"] = case["basic"]
        kept = case.get("release")
        out["release"] = kept and {k: v for k, v in kept.items() if role in ("sending_hospital", "ambulance_service") or k not in ("freed_by", "reason")}
        if role == "driver":  # why a hospital declined is between the hospitals and the service
            answer.pop("reason", None)
        if role in ("sending_hospital", "ambulance_service"):
            out["declined"] = [{"hospital": self._hospital(hospitals[d["hospital"]]), "reason": d["reason"], "at": d["at"]}
                               for d in case["declined"]]
        if case["ambulance"]:
            a = self.store.ambulances()[case["ambulance"]["id"]]
            out["ambulance"] = {"id": a["id"], "type": a["type"], "driver_name": a["driver_name"], "equipment": a["equipment"],
                                "assigned_at": case["ambulance"]["assigned_at"]}
        else:
            out["ambulance"] = None
        out["checklist"] = case["checklist"]
        out["readiness"] = self._readiness(case)
        out["equipment_check"] = case["equipment"]
        if role == "driver":
            out["next_step"] = self._next(case) if case["status"] == OPEN else None
            out["equipment_needed"] = self._equipment_needed(case)
        out["position"], out["eta"] = self.live(case) if case["status"] == OPEN and driver_step != "handover_done" else (None, None)
        out["next_action"] = self._next_action(case, role)
        return out

    def _next_action(self, case, role):
        """The one thing this person should do now, as a plain word; None when it is somebody else's turn."""
        if case["status"] == CONFIRMING:
            if role == "receiving_hospital":
                return "confirm_received"
            return "check_not_arrived" if role != "driver" and case["confirmation"]["state"] == "not_arrived" else None
        if case["status"] != OPEN:
            return None
        answer = case["answer"]["state"]
        if role == "sending_hospital":
            return "choose_another_hospital" if answer == DECLINED else None
        if role == "ambulance_service":
            if case["help"] and not case["help"]["seen_at"]:
                return "answer_help"
            if (case.get("release") or {}).get("service_told_at"):
                return "free_ambulance"
            return None if case["ambulance"] else "assign_ambulance"
        if role == "receiving_hospital":
            if answer == WAITING:  # an answer is refused once the ambulance is there: then only the patient is left to confirm
                there = case["driver_step"] == "reached_hospital"
                return "answer_referral" if not there else None if case["confirmation"]["hospital_at"] else "confirm_received"
            return None if case["confirmation"]["hospital_at"] or self._readiness(case)["ready"] else "get_ready"
        if role == "driver":
            step = self._next(case)
            return "wait_for_hospital" if step in ("on_the_way", "reached_hospital") and answer == DECLINED else step
        return None

    def cases(self, username, role, status=None):
        with self.lock:
            if role == "ambulance_service":
                found = self.store.cases(status=status)
            elif role == "driver":
                found = self.store.cases("driver", username, status)
            elif role in ("sending_hospital", "receiving_hospital"):
                found = self.store.cases(role.split("_")[0], self.store.org(username), status)
                if role == "receiving_hospital":
                    found = [c for c in found if c["answer"]["state"] != DECLINED]
            else:
                raise Refused(403, "this user has no cases")
            return [self.view(c, role) for c in found]

    # ---- referral ----------------------------------------------------------------

    def create(self, username, role, body):
        hospitals, own = self.store.hospitals(), self.store.org(username)
        if not body["staff_confirmed"]:
            raise Refused(422, "a member of staff must check the form before it is sent (staff_confirmed)")
        self._check_text(body, "reason", "note", "contact_person", "other_need")
        if "other" in body["needs"] and not (body.get("other_need") or "").strip():
            raise Refused(422, "say what the other need is (other_need)")
        self._can_receive(hospitals, own, body["receiving_hospital"])
        with self.lock:
            known = body.get("request_id") and self.store.by_request(username, body["request_id"])
            if known:  # the same form sent twice
                return self.view(known, role)
            at = self.now().isoformat()
            case = {"id": secrets.token_urlsafe(9), "patient_code": "P-" + "".join(secrets.choice(CODE_LETTERS) for _ in range(5)),
                    "simulated": bool(self.cfg["demo_mode"]), "status": OPEN, "created_at": at, "updated_at": at, "created_by": username,
                    "request_id": body.get("request_id"), "sending": own, "receiving": body["receiving_hospital"],
                    "referral": {"priority": body["priority"], "reason": body["reason"].strip(), "needs": list(dict.fromkeys(body["needs"])),
                                 "other_need": body.get("other_need"), "age_group": body["age_group"], "ambulance_type": body["ambulance_type"],
                                 "contact_person": body["contact_person"].strip(), "note": body.get("note") or "",
                                 "ai_filled": sorted(set(body.get("ai_filled") or [])), "confirmed_by": username},
                    "asked": 0, "declined": [], "ambulance": None, "attempt": 0, "driver_step": None, "equipment": None,
                    "help": None, "closed_at": None, "cancel_reason": None, "alert_id": None, "eta_at_departure": None,
                    "basic": None, "times_ref": None, "confirmation": self._unconfirmed(), "release": None}
            change = Change(self, case, username, role)
            change.step("referral_sent")
            change.note("referral_sent")
            self._ask(change, ["sending", "receiving", "service"])  # one event, everybody at the same moment
            change.save()
            return self.view(case, role)

    @staticmethod
    def _unconfirmed():
        return {"state": None, "driver_at": None, "hospital_at": None, "reminders": 0, "reminded_at": None, "not_arrived_at": None, "note": None}

    def _check_text(self, body, *fields):
        for field in fields:
            found = private(body.get(field))
            if found:
                raise Refused(422, f"{field} seems to contain {found}. Remove it: use only the patient code")

    @staticmethod
    def _can_receive(hospitals, own, wanted):
        if wanted not in hospitals:
            raise Refused(422, "no such receiving hospital")
        if wanted == own:
            raise Refused(422, "choose a hospital other than your own")

    def _ask(self, change, whom):
        """Put the case to its receiving hospital, with a fresh checklist made from the needs."""
        case = change.case
        h, r = self.store.hospitals()[case["receiving"]], case["referral"]
        case["asked"] += 1
        case["answer"] = {"state": WAITING, "asked_at": change.at, "answered_at": None, "reason": None, "limits": None,
                          "cannot_provide": [], "reminders": 0, "reminded_at": None}
        items = [(n, words.NEEDS[n] if n != "other" else {"en": r["other_need"], "hi": r["other_need"]}) for n in r["needs"]]
        case["checklist"] = [{"id": n, "label": label, "status": "not_started", "who": None, "updated_at": None}
                             for n, label in [*items, ("entry_gate", words.two("Entry gate", "प्रवेश द्वार"))]]
        case["entry_gate"], case["near_sent"] = h["gate"], []
        change.step("hospital_asked", case["asked"])
        change.tell("referral_received", whom, priority=words.PRIORITIES[r["priority"]], code=case["patient_code"],
                    data={"priority": r["priority"]})

    def shortlist(self, username, needs, case_id=None):
        own, gone = self.store.org(username), set()
        if case_id:
            case = self._mine(username, "sending_hospital", case_id)
            gone = {d["hospital"] for d in case["declined"]}
        hospitals = self.store.hospitals()
        if self.real:
            hospitals = {n: self.with_capacity(h) for n, h in hospitals.items()}
        return {"hospitals": self.arrivals.shortlist(hospitals, hospitals[own], needs, {own, *gone}),
                "how": "Simple rules: hospitals with everything you need first, then the shortest estimated time. You choose."}

    def with_capacity(self, h):
        """A hospital with what its own staff said, if that is not too old."""
        told, hours = self.capacity.get(h["id"]), self.cfg["capacity_stale_h"]
        if not told:
            return {**h, "can": None, "note": "This hospital has not told RAAHI what it can take. Call them."}
        at = datetime.fromisoformat(told["at"])
        when = (at + timedelta(minutes=self.service.env.city["utc_offset_minutes"])).strftime("%d %b, %H:%M")
        if self.now() - at > timedelta(hours=hours):
            return {**h, "can": None, "note": f"Last told by the hospital on {when}, which is too old. Call them."}
        return {**h, "can": {k: int(v) for k, v in told["can"].items()}, "asked": True, "note": f"Told by the hospital on {when}. They must still accept."}

    def answer(self, username, role, case_id, body):
        with self.lock:
            org = self.store.org(username)
            again = self.store.case(case_id)
            if again and again["declined"] and again["declined"][-1]["hospital"] == org and again["answer"]["state"] == DECLINED \
                    and again["receiving"] == org and body["answer"] == DECLINED:
                return self._gone(again)  # the same tap twice
            case = self._open(username, role, case_id)
            if case["driver_step"] in ("reached_hospital", "handover_done"):
                raise Refused(409, "the ambulance is already at your hospital")
            self._check_text(body, "reason", "limits")
            reason, limits = (body.get("reason") or "").strip(), (body.get("limits") or "").strip()
            old = case["answer"]
            if body["answer"] == old["state"] and (old["state"] == ACCEPTED or old["state"] == LIMITED and limits == old["limits"]
                                                   and (body.get("cannot_provide") or []) == old["cannot_provide"]):
                return self.view(case, role)  # the same tap twice
            if body["answer"] == DECLINED and not reason:
                raise Refused(422, "say why the patient cannot be taken")
            if body["answer"] == LIMITED and not limits:
                raise Refused(422, "say what the limits are")
            change = Change(self, case, username, role)
            case["answer"].update(state=body["answer"], answered_at=change.at, reason=reason or None,
                                  limits=limits or None if body["answer"] == LIMITED else None,
                                  cannot_provide=body.get("cannot_provide") or [] if body["answer"] == LIMITED else [])
            name = self.store.hospitals()[org]["name"]
            change.note(f"hospital_{body['answer']}", reason or limits)
            if body["answer"] == DECLINED:
                case["declined"].append({"hospital": org, "reason": reason, "at": change.at})
                change.step("hospital_declined", case["asked"])
                change.tell("hospital_declined", ["sending", "service", "driver"], hospital=name)
                self._drop_approval(change)
                change.save()
                self.guides.pop(case_id, None)
                return self._gone(case)
            change.step("hospital_accepted", case["asked"])
            change.tell(f"hospital_{body['answer']}", ["sending", "service", "driver"], hospital=name)
            change.save()
            return self.view(case, role)

    @staticmethod
    def _gone(case):
        """All a hospital keeps of a patient it declined."""
        return {"id": case["id"], "status": case["status"], "hospital_answer": {"state": DECLINED}}

    def change_hospital(self, username, role, case_id, wanted, reason):
        with self.lock:
            case = self._open(username, role, case_id)
            if case["driver_step"] == "reached_hospital":
                raise Refused(409, "the ambulance is already at the hospital: cancel this case and send a new referral")
            hospitals = self.store.hospitals()
            self._can_receive(hospitals, case["sending"], wanted)
            declined = case["answer"]["state"] == DECLINED
            if wanted == case["receiving"] and not declined:
                return self.view(case, role)
            if wanted in {d["hospital"] for d in case["declined"]}:
                raise Refused(409, "that hospital has declined this patient")
            if not declined and not (reason or "").strip():
                raise Refused(422, "say why the hospital is changed")
            self._check_text({"reason": reason}, "reason")
            change = Change(self, case, username, role)
            if not declined:
                change.tell("request_withdrawn", ["receiving"], code=case["patient_code"])
            self._drop_approval(change)
            case["receiving"] = wanted
            change.note("hospital_changed", reason or "declined by the last one")
            change.tell("hospital_changed", ["driver", "service", "sending"], hospital=hospitals[wanted]["name"],
                        data={"hospital_id": wanted})
            self._ask(change, ["receiving"])
            if case["basic"]:
                self._tell_basic(change, ["receiving"])  # the sender knows it already
            self.guides.pop(case_id, None)
            self._tell_authority_route(change)
            change.save()
            return self.view(case, role)

    def cancel(self, username, role, case_id, reason):
        with self.lock:
            case = self._mine(username, role, case_id)
            if not (case["status"] == CONFIRMING and case["confirmation"]["state"] == "not_arrived"):  # then it may still be ended by hand
                self._open(username, role, case_id)
            if case["confirmation"]["hospital_at"]:
                raise Refused(409, "the hospital has confirmed the patient: this transfer took place")
            if not reason.strip():
                raise Refused(422, "say why the case is cancelled")
            self._check_text({"reason": reason}, "reason")
            change = Change(self, case, username, role)
            case.update(status=CANCELLED, closed_at=change.at, cancel_reason=reason.strip())
            change.step("cancelled")
            change.note("cancelled", reason)
            whom = ["sending", "service", "driver"] + (["receiving"] if case["answer"]["state"] != DECLINED else [])
            change.tell("case_cancelled", whom)
            self._finish(change)
            return self.view(case, role)

    def _finish(self, change):
        """What the driver's handover and cancelling share: alerts end, the ambulance is free, the raw track is deleted."""
        case = change.case
        self._end_emergency(change)
        change.more["track"] = "delete"
        change.save()
        for kept in (self.guides, self.sims, self.jumps):
            kept.pop(case["id"], None)

    # ---- ambulance service -------------------------------------------------------

    def fleet(self):
        busy, duty = self.store.busy(), self.store.duty() if self.real else {}
        out = []
        for a in self.store.ambulances().values():
            if a.get("retired"):
                continue
            row = {**{k: a.get(k) for k in ("id", "type", "equipment", "driver_name", "lat", "lon")}, "free": a["id"] not in busy, "case_id": busy.get(a["id"])}
            if self.real:
                row.update(self.whereabouts(duty.get(a["driver"]), a["driver"]))
            out.append(row)
        return out

    def arrive(self, driver, change):
        """A driver's screen opened or closed its live connection."""
        with self.lock:
            self.watching[driver] = max(0, self.watching.get(driver, 0) + change)

    def screen(self, change):
        with self.lock:
            self.screens = max(0, self.screens + change)

    def presence(self):
        """{ambulance: how its driver is connected}, for the ambulance service."""
        return {a["id"]: f"{'connected' if a['tracking']['connected'] else 'disconnected'}, {a['tracking']['state']}" for a in self.fleet()}

    def whereabouts(self, duty, driver):
        """What is really known about where a driver is. Never a guess."""
        last = duty and duty["last"]
        age = last and max(0, round((self.now() - datetime.fromisoformat(last["at"])).total_seconds()))
        state = "never" if not last else "off" if not duty["sharing"] else "stale" if age > self.cfg["position_stale_s"] else "live"
        return {"lat": last and last["lat"], "lon": last and last["lon"],
                "tracking": {"state": state, "age_s": age, "accuracy_m": last and last.get("accuracy_m"), "connected": bool(self.watching.get(driver))}}

    def _equipment_needed(self, case):
        items = ["stretcher", "oxygen", *(e for n in case["referral"]["needs"] for e in FOR_NEED.get(n, []))]
        return [{"id": e, "label": words.EQUIPMENT[e]} for e in dict.fromkeys(items)]

    def _suits(self, case, a):
        lacks = [e["id"] for e in self._equipment_needed(case) if e["id"] not in a["equipment"]]
        right_type = a["type"] == "advanced" or case["referral"]["ambulance_type"] == "basic"
        warnings = ([] if right_type else ["advanced life support was asked for; this is a basic ambulance"]) \
            + ([f"does not carry: {', '.join(lacks)}"] if lacks else [])
        return right_type, lacks, warnings

    def free_ambulances(self, username, role, case_id):
        case = self._open(username, role, case_id)
        pickup = self.store.hospitals()[case["sending"]]
        to, place = (pickup["lat"], pickup["lon"]), lambda a: (a["lat"], a["lon"])
        out, counted = [], {True: 0, False: 0}
        free = [a for a in self.fleet() if a["free"]]
        for a in (a for a in free if a["lat"] is None):  # nobody knows where it is, so nobody knows how long it takes
            right, lacks, warnings = self._suits(case, a)
            out.append({**a, "right_type": right, "missing_equipment": lacks, "warnings": [*warnings, "place not known: the driver's phone has not shared it"], "estimate": None})
        for a in sorted((a for a in free if a["lat"] is not None), key=lambda a: arrival.metres(place(a), to)):
            right, lacks, warnings = self._suits(case, a)
            if self.real and a["tracking"]["state"] != "live":
                warnings = [*warnings, "its place is old: the time may be wrong"]
            counted[right] += 1  # only the nearest of each kind on the road map: it takes time, and others wait for it
            near = counted[right] <= self.cfg["ambulances_on_map"]
            estimate = self.arrivals.between(place(a), to)["estimate"] if near else self.arrivals.rough(place(a), to)
            out.append({**a, "right_type": right, "missing_equipment": lacks, "warnings": warnings, "estimate": estimate})
        return sorted(out, key=lambda a: (not a["right_type"], a["estimate"] is None, a["estimate"]["minutes"] if a["estimate"] else 0))

    def assign(self, username, role, case_id, ambulance_id, reason=None, basic_reason=None):
        with self.lock:
            case = self._open(username, role, case_id)
            a = self.store.ambulances().get(ambulance_id)
            if not a or a.get("retired"):
                raise Refused(422, "no such ambulance")
            before = case["ambulance"]
            if before and before["id"] == ambulance_id:
                return {**self.view(case, role), "warnings": self._suits(case, a)[2]}
            if before and case["driver_step"] == "reached_hospital":
                raise Refused(409, "the ambulance is already at the hospital")
            if before and not (reason or "").strip():
                raise Refused(422, "this case has an ambulance: say why it is replaced")
            right_type, lacks, warnings = self._suits(case, a)
            basic_reason = (basic_reason or "").strip()
            if not right_type and not basic_reason:
                raise Refused(422, {"message": "advanced life support was asked for and this is a basic ambulance: confirm with a short reason (basic_reason)",
                                    "needs_field": "basic_reason", "missing_equipment": lacks})
            self._check_text({"reason": reason, "basic_reason": basic_reason}, "reason", "basic_reason")
            change = Change(self, case, username, role)
            if before:
                change.tell("job_withdrawn", ["driver"])
                self._end_emergency(change)
            case["attempt"] += 1
            case["basic"] = None if right_type else {"reason": basic_reason, "missing_equipment": lacks, "confirmed_by": username, "at": change.at}
            case.update(ambulance={"id": a["id"], "driver": a["driver"], "assigned_at": change.at}, driver_step=None,
                        equipment=None, help=None, alert_id=None, near_sent=[], eta_at_departure=None)
            change.more["track"] = "delete"  # the positions of the other ambulance say nothing about this one
            change.step("ambulance_assigned", case["attempt"])
            change.note("ambulance_replaced" if before else "ambulance_assigned", f"{a['id']} {reason or ''}".strip())
            pickup = self.store.hospitals()[case["sending"]]["name"]
            change.tell("job_assigned", ["driver"], pickup=pickup, data={"priority": case["referral"]["priority"]})
            hospitals = ["sending", "receiving"] if case["answer"]["state"] != DECLINED else ["sending"]
            change.tell("ambulance_assigned", [*hospitals, "service"], ambulance=a["id"], data={"ambulance_id": a["id"]})
            if not right_type:
                change.note("basic_ambulance_confirmed", f"{a['id']}: {basic_reason}; missing: {', '.join(lacks) or 'nothing on our list'}")
                self._tell_basic(change, hospitals)
            try:
                change.save()
            except Taken:
                raise Refused(409, "that ambulance already has a job") from None
            for kept in (self.guides, self.sims, self.jumps):
                kept.pop(case_id, None)
            if self.real and not self.watching.get(a["driver"]):
                warnings = [*warnings, "the driver's screen is not connected: call the driver"]
            return {**self.view(case, role), "warnings": warnings}

    @staticmethod
    def _tell_basic(change, whom):
        lacks = change.case["basic"]["missing_equipment"]
        change.tell("basic_ambulance_assigned", whom, ambulance=change.case["ambulance"]["id"], data={"missing_equipment": lacks},
                    items=words.join([words.EQUIPMENT[e] for e in lacks]) if lacks else words.NOTHING)

    def help_seen(self, username, role, case_id):
        with self.lock:
            case = self._open(username, role, case_id)
            if not case["help"]:
                raise Refused(409, "nobody has asked for help")
            if not case["help"]["seen_at"]:
                change = Change(self, case, username, role)
                case["help"]["seen_at"] = change.at
                change.note("help_seen")
                change.tell("help_seen", ["driver"])
                change.save()
            return self.view(case, role)

    # ---- driver --------------------------------------------------------------------

    @staticmethod
    def _next(case):
        """The driver's next step, or None after the last."""
        done = STEPS.index(case["driver_step"]) + 1 if case["driver_step"] else 0
        return STEPS[done] if done < len(STEPS) else None

    def step(self, username, role, case_id, step, by=""):
        with self.lock:
            case = self._mine(username, role, case_id)
            done = [s["step"] for s in self.store.steps(case_id) if s["attempt"] == case["attempt"] and s["step"] in STEPS]
            if step in done:  # tapped twice, or sent again after a lost answer
                return {**self.view(case, role), "repeated": True}
            if case["status"] != OPEN:
                raise Refused(409, f"this case is {SAID[case['status']]}")
            if step != self._next(case):
                raise Refused(409, {"message": f"the next step is {self._next(case)}", "next_step": self._next(case)})
            if step in ("on_the_way", "reached_hospital") and case["answer"]["state"] == DECLINED:
                raise Refused(409, {"message": "the hospital declined; another one is being chosen", "next_step": step})
            guide = self._guide(case, step) if step in ("patient_on_board", "on_the_way") else None
            change = Change(self, case, username, role)
            case["driver_step"] = step
            change.step(step, case["attempt"])
            change.note(step, by)
            if step == "patient_on_board" and case["referral"]["priority"] == "critical":
                self._inform_authority(change, guide)  # before anybody else is told
            change.tell("step_done", ["sending", "receiving", "service", "driver"] if case["answer"]["state"] != DECLINED
                        else ["sending", "service", "driver"], step=words.DONE[step], data={"step": step})
            if step == "on_the_way":
                e = guide["estimate"]
                case["eta_at_departure"] = e["minutes"]
                change.tell("ambulance_left", ["receiving", "sending"], minutes=max(1, round(e["minutes"])), data={"minutes": e["minutes"]})
            if step == "reached_hospital":
                change.tell("ambulance_arrived", ["receiving", "sending"])
                self._end_emergency(change)
            if step == "handover_done":
                early = case["confirmation"]["hospital_at"]  # the hospital was quicker than the driver
                case.update(status=CONFIRMING)
                case["confirmation"].update(state="confirmed" if early else "waiting", driver_at=change.at)
                if early:
                    self._close(change, CLOSED)
                self._leave_at_hospital(change)
                self._finish(change)
            else:
                change.save()
            if guide:
                self.guides[case_id] = guide
            return {**self.view(case, role), "repeated": False}

    def _close(self, change, status):
        change.case.update(status=status, closed_at=change.at)
        change.tell("case_closed" if status == CLOSED else "case_closed_unconfirmed", ["sending", "receiving", "service", "driver"],
                    code=change.case["patient_code"])
        change.more["times"] = self._training_row(change.case, change)

    def received(self, username, role, case_id):
        """The receiving hospital's tap: "Patient received"."""
        with self.lock:
            case = self._mine(username, role, case_id)
            c = case["confirmation"]
            if c["hospital_at"]:
                return self.view(case, role)  # tapped twice
            if case["status"] == CANCELLED or case["driver_step"] not in ("reached_hospital", "handover_done"):
                raise Refused(409, "this case was cancelled" if case["status"] == CANCELLED else "the ambulance has not reached the hospital yet")
            change = Change(self, case, username, role)
            c["hospital_at"] = change.at
            change.step("hospital_confirmed")
            change.note("patient_received")
            change.tell("patient_received", ["sending", "service", "receiving"], hospital=self.store.hospitals()[case["receiving"]]["name"],
                        code=case["patient_code"])
            if case["status"] == CONFIRMING:
                c["state"] = "confirmed"
                self._close(change, CLOSED)
            elif case["status"] == UNCONFIRMED:  # stays closed as it was; the late answer is added to the record
                c["state"] = "confirmed_late"
                change.more["times"] = self._training_row(case, change)
            else:  # quicker than the driver: the ambulance is there and the patient is received, so the track has done its work
                change.more["track"] = "delete"
            change.save()
            return self.view(case, role)

    def _driver_late(self, case, now):
        """The hospital has the patient, but the driver has not tapped: remind the driver, then tell the ambulance service.
        The ambulance is never freed here, because the crew may still be busy."""
        at = case["confirmation"]["hospital_at"]
        if not at:
            return
        waited = (now - datetime.fromisoformat(at)).total_seconds()
        kept = case.get("release") or dict.fromkeys(("driver_reminded_at", "service_told_at", "freed_at", "freed_by", "reason"))
        change = Change(self, case, "system", "system")
        if waited >= self.cfg["driver_remind_s"] and not kept["driver_reminded_at"]:
            kept["driver_reminded_at"] = change.at
            change.note("driver_reminded_to_finish")
            change.tell("driver_handover_reminder", ["driver"], code=case["patient_code"])
        if waited >= self.cfg["driver_late_s"] and not kept["service_told_at"]:
            kept["service_told_at"] = change.at
            change.note("service_told_ambulance_still_busy")
            change.tell("ambulance_still_busy", ["service"], ambulance=case["ambulance"]["id"], minutes=int(waited // 60),
                        data={"ambulance_id": case["ambulance"]["id"], "minutes": int(waited // 60)})
        if change.events:
            case["release"] = kept
            change.save()

    def free_ambulance(self, username, role, case_id, reason):
        """The ambulance service says that the crew has finished, though the driver has not tapped."""
        with self.lock:
            case = self._mine(username, role, case_id)
            kept = case.get("release") or {}
            if kept.get("freed_at"):
                return self.view(case, role)  # tapped twice
            self._open(username, role, case_id)
            if not kept.get("service_told_at"):
                raise Refused(409, "not yet: the hospital must have confirmed the patient, and the driver must have had time to tap Handover done")
            self._check_text({"reason": reason}, "reason")
            change = Change(self, case, username, role)
            kept.update(freed_at=change.at, freed_by=username, reason=reason)
            case["confirmation"]["state"] = "confirmed"
            change.step("ambulance_freed", case["attempt"])
            change.note("ambulance_freed", reason)
            change.tell("ambulance_freed", ["driver", "service"], ambulance=case["ambulance"]["id"], data={"ambulance_id": case["ambulance"]["id"]})
            self._close(change, CLOSED)
            self._leave_at_hospital(change)
            self._finish(change)
            return self.view(case, role)

    def _leave_at_hospital(self, change):
        case = change.case
        if self.real:  # where it goes next is known from the driver's phone only
            return
        a, h = self.store.ambulances()[case["ambulance"]["id"]], self.store.hospitals()[case["receiving"]]
        change.more["ambulance"] = {**a, "lat": h["lat"], "lon": h["lon"]}  # free again, at that hospital

    def not_arrived(self, username, role, case_id, note):
        """The receiving hospital says that the patient is not there. The case stays open, or is opened again."""
        with self.lock:
            case = self._mine(username, role, case_id)
            c = case["confirmation"]
            if case["status"] not in (CONFIRMING, UNCONFIRMED) or c["hospital_at"]:
                raise Refused(409, "the hospital has already confirmed the patient" if c["hospital_at"] else "the driver has not reported a handover")
            if c["state"] == "not_arrived":
                return self.view(case, role)
            self._check_text({"note": note}, "note")
            change = Change(self, case, username, role)
            case.update(status=CONFIRMING, closed_at=None)
            c.update(state="not_arrived", not_arrived_at=change.at, note=(note or "").strip() or None)
            if case["times_ref"]:  # its times are not to be trusted any more
                change.more["times"] = {"case_ref": case["times_ref"], "drop": True}
            change.step("hospital_said_not_arrived")
            change.note("patient_not_arrived", note)
            change.tell("patient_not_arrived", ["service", "sending", "receiving"], hospital=self.store.hospitals()[case["receiving"]]["name"],
                        code=case["patient_code"], ambulance=case["ambulance"]["id"], data={"ambulance_id": case["ambulance"]["id"]})
            change.save()
            return self.view(case, role)

    def _confirming(self, case, now):
        """No tap from the hospital yet: remind it, and in the end close the case without it."""
        c = case["confirmation"]
        if c["state"] != "waiting":
            return
        since = lambda at: (now - datetime.fromisoformat(at)).total_seconds()
        change = Change(self, case, "system", "system")
        # never closed without a reminder first, and time to act on it, even if the server was off all the while
        if since(c["driver_at"]) >= self.cfg["confirm_close_s"] and c["reminders"] and since(c["reminded_at"]) >= self.cfg["confirm_remind_s"]:
            c["state"] = "not_confirmed"
            change.step("closed_unconfirmed")
            change.note("closed_not_confirmed_by_hospital")
            self._close(change, UNCONFIRMED)
        elif since(c["reminded_at"] or c["driver_at"]) >= self.cfg["confirm_remind_s"]:
            c.update(reminders=c["reminders"] + 1, reminded_at=change.at)
            change.note("hospital_reminded_to_confirm")
            change.tell("handover_reminder", ["receiving"], code=case["patient_code"], data={"reminders": c["reminders"]})
        else:
            return
        change.save()

    def equipment_check(self, username, role, case_id, items):
        with self.lock:
            case = self._open(username, role, case_id)
            needed = self._equipment_needed(case)
            missing = [e for e in needed if not items.get(e["id"])]
            found = {e["id"]: bool(items.get(e["id"])) for e in needed}
            if case["equipment"] and case["equipment"]["items"] == found:
                return self.view(case, role)  # the same check sent twice
            change = Change(self, case, username, role)
            case["equipment"] = {"items": found, "missing": [e["id"] for e in missing],
                                 "at": change.at, "blocks": False}
            change.note("equipment_check", "missing: " + ", ".join(e["id"] for e in missing) if missing else "all there")
            if missing:
                change.tell("equipment_warning", ["service"], ambulance=case["ambulance"]["id"], items=words.join([e["label"] for e in missing]))
            change.save()
            return self.view(case, role)

    def ask_help(self, username, role, case_id, kind):
        with self.lock:
            case = self._open(username, role, case_id)
            if case["help"] and case["help"]["kind"] == kind and not case["help"]["seen_at"]:
                return self.view(case, role)  # already asked, not yet seen
            change = Change(self, case, username, role)
            case["help"] = {"kind": kind, "at": change.at, "seen_at": None}
            change.note("help_needed", kind)
            change.tell("help_needed", ["service", "sending"], ambulance=case["ambulance"]["id"], kind=words.HELP[kind], data={"kind": kind})
            change.save()
            return self.view(case, role)

    def navigation(self, username, role, case_id):
        case = self._open(username, role, case_id)
        target, name = self._target(case)
        if name is None:
            raise Refused(409, "the ambulance is at the hospital")
        if name == "receiving_hospital" and case["answer"]["state"] == DECLINED:
            raise Refused(409, "the hospital declined; another one is being chosen")
        link = "https://www.google.com/maps/dir/?" + urlencode(
            {"api": 1, "destination": f"{target['lat']},{target['lon']}", "travelmode": "driving", "dir_action": "navigate"})
        return {"to": name, "hospital": self._hospital(target), "entry_gate": case["entry_gate"] if name == "receiving_hospital" else None,
                "google_maps_url": link,
                "hospital_has_accepted": case["answer"]["state"] in (ACCEPTED, LIMITED) if name == "receiving_hospital" else None}

    def _target(self, case, step=None):
        """(hospital, which) the ambulance is heading for."""
        step, hospitals = step or case["driver_step"], self.store.hospitals()
        if step in (None, "accepted", "started"):
            return hospitals[case["sending"]], "pickup"
        if step in ("reached_hospital", "handover_done"):
            return hospitals[case["receiving"]], None
        return hospitals[case["receiving"]], "receiving_hospital"

    # ---- live position and arrival ---------------------------------------------------

    def _here(self, case, step=None):
        """(lat, lon) of the ambulance as far as known, and the stored position if there is one."""
        seen = self.store.position(case["id"])
        if seen:
            return (seen["lat"], seen["lon"]), seen
        if (step or case["driver_step"]) in ("reached_patient", "patient_on_board", "on_the_way"):
            place = self.store.hospitals()[case["sending"]]
        elif case["ambulance"]:
            place = self.store.ambulances()[case["ambulance"]["id"]]
            if self.real:
                place = (self.store.duty().get(place["driver"]) or {}).get("last")
                if not place:
                    return None, None
        else:
            return None, None
        return (place["lat"], place["lon"]), None

    def _guide(self, case, step=None):
        """The estimate from where the ambulance is, worked out again at most every few seconds."""
        target, to = self._target(case, step)
        here, _ = self._here(case, step)
        if to is None or here is None or (to == "receiving_hospital" and case["answer"]["state"] == DECLINED):
            return None
        kept, now = self.guides.get(case["id"]), self.now()
        if kept and kept["key"] == (to, target["id"]) and (now - kept["at"]).total_seconds() < self.cfg["eta_refresh_s"]:
            return kept
        found = self.arrivals.between(here, (target["lat"], target["lon"]))
        found["estimate"]["to"] = to
        found.update(key=(to, target["id"]), at=now, origin=here)
        self.guides[case["id"]] = found
        return found

    def live(self, case):
        """(position, eta) as shown on the screens. eta is None once the ambulance is there."""
        here, seen = self._here(case)
        position = None
        if seen:
            age = max(0, round((self.now() - datetime.fromisoformat(seen["at"])).total_seconds()))
            position = {"lat": seen["lat"], "lon": seen["lon"], "at": seen["at"], "age_s": age, "stale": age > self.cfg["position_stale_s"],
                        "simulated": bool(seen["simulated"]), **{k: seen[k] for k in ("accuracy_m", "speed_kmh", "heading", "received_at")}}
        guide = self._guide(case) if case["ambulance"] else None
        # an estimate from an old position, or from none, must not look like one from where the ambulance is now
        return position, guide and {**guide["estimate"], "live_position": bool(position) and not position["stale"]}

    def _unbelievable(self, case_id, before, here, at):
        """A jump that no vehicle can make is not believed until a second position agrees with it."""
        def possible(a, a_at):
            far, passed = arrival.metres(a, here), abs((at - a_at).total_seconds())
            return far <= self.cfg["jump_m"] or far / max(passed, 1) * 3.6 <= self.cfg["jump_kmh"]

        doubted = self.jumps.pop(case_id, None)
        if not before or possible((before["lat"], before["lon"]), datetime.fromisoformat(before["at"])) or doubted and possible(*doubted):
            return False
        self.jumps[case_id] = (here, at)
        return True

    def position(self, username, role, case_id, lat, lon, seq=None, age_s=0, simulated=False, **more):
        """age_s: how long ago the phone measured it, so that one sent late is not taken for new. more: accuracy_m, speed_kmh, heading."""
        with self.lock:
            case = self._open(username, role, case_id)
            if case["driver_step"] in (None, "reached_hospital"):
                raise Refused(409, "a position is taken only between accepting the job and reaching the hospital")
            centre = self.service.env.latlon(*self.service.env.engine.centre)
            if arrival.metres(centre, (lat, lon)) > self.service.env.city["max_position_km"] * 1000:
                raise Refused(422, "this position is far outside the city")
            before, at, ignored = self.store.position(case_id), self.now() - timedelta(seconds=age_s or 0), None
            if before and (seq is not None and before["phone_seq"] is not None and seq <= before["phone_seq"] or at < datetime.fromisoformat(before["at"])):
                ignored = "older"
            elif not simulated and self._unbelievable(case_id, before, (lat, lon), at):
                ignored = "jump"
            else:
                self.store.add_position(case_id, at.isoformat(), lat, lon, simulated, seq if seq is not None else before and before["phone_seq"],
                                        received_at=self.now().isoformat(), **more)
                if self.real:  # the phone is on: the same place says where the ambulance is after this job
                    kept = self.store.duty().get(username)
                    self.store.save_duty(username, True, kept["since"] if kept and kept["sharing"] else self.now().isoformat(),
                                         {"lat": lat, "lon": lon, "at": at.isoformat(), "received_at": self.now().isoformat(), **more})
                if (self.now() - at).total_seconds() <= self.cfg["position_stale_s"]:  # an old one tells nobody that the ambulance is near
                    self._nearing(case)
                    self._follow(case, before and (before["lat"], before["lon"]), (lat, lon))
            return {**self.position_reply(case), "ignored": ignored}

    def position_reply(self, case):
        position, eta = self.live(case)
        out = {"case_id": case["id"], "position": position, "eta": eta}
        edge = self.edges().get(case["receiving"]) if position and not position["stale"] and case["driver_step"] == "on_the_way" else None
        if edge and edge.covers(Point(position["lon"], position["lat"])):
            out["inside_hospital"] = case["receiving"]  # asks the driver "are you there?"; the step itself is always a person's tap
        return out

    def _nearing(self, case):
        """10 and 5 minutes away. If several apply at once, only the nearest is said."""
        if case["driver_step"] != "on_the_way":
            return
        guide = self._guide(case)
        if not guide:
            return
        minutes = guide["estimate"]["minutes"]
        due = [m for m in self.cfg["near_minutes"] if minutes <= m and m not in case["near_sent"]]
        if due:
            change = Change(self, case, "system", "system")
            case["near_sent"] += due
            change.tell("ambulance_near", ["receiving", "sending"], minutes=max(1, round(minutes)), data={"within": min(due), "minutes": minutes})
            change.save()

    # ---- receiving hospital ------------------------------------------------------------

    def _readiness(self, case):
        waiting = [i for i in case["checklist"] if i["status"] != "ready"]
        accepted = case["answer"]["state"] in (ACCEPTED, LIMITED)
        return {"ready": accepted and not waiting, "missing": [i["id"] for i in waiting], "missing_text": [i["label"] for i in waiting],
                "entry_gate": case["entry_gate"]}

    def checklist(self, username, role, case_id, item_id, status, who):
        return self._prepare(username, role, case_id, item_id, status, who)

    def gate(self, username, role, case_id, gate):
        return self._prepare(username, role, case_id, "entry_gate", "ready", None, gate)

    def _prepare(self, username, role, case_id, item_id, status, who, gate=None):
        with self.lock:
            case = self._open(username, role, case_id)
            if case["answer"]["state"] == WAITING:
                raise Refused(409, "accept the patient first")
            self._check_text({"who": who, "gate": gate}, "who", "gate")
            item = next((i for i in case["checklist"] if i["id"] == item_id), None)
            if not item:
                raise Refused(404, "no such item on the checklist")
            if item["status"] == status and item["who"] == (who or item["who"]) and gate in (None, case["entry_gate"]):
                return self.view(case, role)
            change = Change(self, case, username, role)
            item.update(status=status, who=who or item["who"], updated_at=change.at)
            if gate:
                case["entry_gate"] = gate
            change.note(f"checklist_{status}", f"{item_id} {gate or ''}".strip())
            ready, name = self._readiness(case), self.store.hospitals()[case["receiving"]]["name"]
            whom = ["driver", "sending", "receiving"]
            if ready["ready"]:
                change.tell("hospital_ready", whom, hospital=name, gate=case["entry_gate"], data=ready)
            else:
                change.tell("readiness_changed", whom, hospital=name, missing=words.join(ready["missing_text"]), data=ready)
            change.save()
            return self.view(case, role)

    # ---- authority and SIMULATED public alerts --------------------------------------------

    def _route_words(self, guide):
        """The main roads ahead and the direction, for the authority: nothing about the patient."""
        far = {}
        for road, m in guide["roads"]:
            if road:
                far[road] = far.get(road, 0) + m
        ends = guide["path"][0], guide["path"][-1]
        way = arrival.compass(arrival.bearing(*ends))
        return {"roads": sorted(far, key=far.get, reverse=True)[:4], "direction": {"key": way, "text": words.DIRECTIONS[way]},
                "note": "our estimate of the route; the driver follows Google Maps and may take another"}

    def _inform_authority(self, change, guide):
        case = change.case
        about = self._route_words(guide) if guide else {"roads": [], "direction": None, "note": "the destination is being chosen"}
        alert = {"id": "A-" + secrets.token_urlsafe(8), "case_id": case["id"], "ambulance": case["ambulance"]["id"], "state": "informed",
                 "route_area": about, "informed_at": change.at, "acknowledged_at": None, "clearing_at": None, "ended_at": None,
                 "public_approval": {"state": "not_approved", "approved_at": None, "approved_by": None}, "public": [], "warned": [], "simulated": case["simulated"]}
        case["alert_id"] = alert["id"]
        change.alerts.append(alert)
        change.note("authority_informed", target=alert["id"])
        change.tell("emergency_started", ["authority"], case=False, ambulance=alert["ambulance"],
                    direction=about["direction"]["text"] if about["direction"] else words.two("not known yet", "अभी पता नहीं"),
                    data={"alert_id": alert["id"]})

    def _tell_authority_route(self, change):
        alert = self._alert_of(change)
        if not alert:
            return
        guide = self._guide(change.case)
        if guide:
            alert["route_area"] = self._route_words(guide)
            change.tell("emergency_updated", ["authority"], case=False, ambulance=alert["ambulance"],
                        direction=alert["route_area"]["direction"]["text"], data={"alert_id": alert["id"]})
        if alert["public_approval"]["state"] == "needs_approval":
            change.tell("public_approval_needed", ["authority"], case=False, ambulance=alert["ambulance"], data={"alert_id": alert["id"]})

    def _alert_of(self, change):
        """The running alert of a case, ready to be changed, or None."""
        found = next((a for a in change.alerts if a["id"] == change.case["alert_id"]), None)
        if not found and change.case["alert_id"]:
            found = self.store.alert(change.case["alert_id"])
            if found and not found["ended_at"]:
                change.alerts.append(found)
        return found if found and not found["ended_at"] else None

    def _end_emergency(self, change):
        self._end_public(change, "the emergency is over")
        alert = self._alert_of(change)
        if alert:
            alert["ended_at"], alert["warned"] = change.at, []
            change.more["forget"] = alert["id"]  # the places warned on the way would tell the route
            change.tell("emergency_ended", ["authority"], case=False, ambulance=alert["ambulance"], data={"alert_id": alert["id"]})

    def _end_public(self, change, why):
        alert = self._alert_of(change)
        for p in alert["public"] if alert else ():
            if p["state"] == "active":
                p.update(state="ended", ended_at=change.at, end_reason=why)
                self.sender.stop(p)
                self._tell_public(change, "public_alert_ended", alert, p)

    def _drop_approval(self, change):
        """The destination changes: what the authority approved was the trip to the old one."""
        self._end_public(change, "the destination changed")
        alert = self._alert_of(change)
        if alert and alert["public_approval"]["state"] in ("approved", "paused"):
            alert["public_approval"] = {"state": "needs_approval", "approved_at": None, "approved_by": None}

    def _tell_public(self, change, kind, alert, p, everybody=True):
        road = p["road"] or words.NO_ROAD
        change.tell(kind, ["authority"], case=False, road=road, data={"alert_id": alert["id"], "public_alert": p})
        if everybody:
            change.tell(kind, ["service", "driver"], road=road, data={"public_alert": p})

    def show_alert(self, alert):
        """For the authority: no case id, no patient code, no hospital, nothing medical."""
        out = {k: v for k, v in alert.items() if k not in ("case_id", "warned")}
        case = self.store.case(alert["case_id"])
        out["position"] = out["eta"] = None
        if case and not alert["ended_at"]:
            position, eta = self.live(case)
            out["position"] = position
            out["eta"] = eta and {k: v for k, v in eta.items() if k != "to"}
        return out

    def alerts(self, open_only):
        with self.lock:
            return [self.show_alert(a) for a in self.store.alerts(open_only)]

    def alert(self, alert_id):
        alert = self.store.alert(alert_id)
        if not alert:
            raise Refused(404, "no such alert")
        with self.lock:
            return self.show_alert(alert)

    def alert_action(self, username, role, alert_id, action):
        with self.lock:
            known = self.store.alert(alert_id)
            if not known:
                raise Refused(404, "no such alert")
            if known["ended_at"]:
                raise Refused(409, "this emergency is over")
            case = self.store.case(known["case_id"])
            change = Change(self, case, username, role)
            alert = self._alert_of(change)
            if action in ("acknowledge", "clearing"):
                field = "acknowledged_at" if action == "acknowledge" else "clearing_at"
                if alert[field]:
                    return self.show_alert(alert)
                alert[field] = change.at
                alert["acknowledged_at"] = alert["acknowledged_at"] or change.at
                alert["state"] = "clearing" if alert["clearing_at"] else "acknowledged"
                change.tell("authority_acknowledged" if action == "acknowledge" else "authority_clearing", ["driver", "service"])
            else:
                self._public_action(change, alert, action)
                if not change.events:
                    return self.show_alert(alert)  # it was so already
            change.note(action, target=alert_id)
            change.save()
            return self.show_alert(alert)

    def _public_action(self, change, alert, action):
        """One approval covers the trip to this destination. The authority can pause or stop at any time."""
        if self.real:
            raise Refused(403, "no service for public warnings is connected, so nobody would be warned")
        approval, case = alert["public_approval"], change.case
        state = approval["state"]
        if action in ("approve_public", "resume_public"):
            if state == "approved":
                return
            if action == "resume_public" and state != "paused":
                raise Refused(409, "nothing is paused: approve the public alerts")
            if case["answer"]["state"] == DECLINED:
                raise Refused(409, "a new destination is being chosen; approve again when it is known")
            new = "approved"
            if action == "approve_public":
                approval.update(approved_at=change.at, approved_by=change.actor)
        else:
            new = {"pause_public": "paused", "stop_public": "stopped"}[action]
            if state == new:
                return
            if state != "approved" and not (new == "stopped" and state == "paused"):
                raise Refused(409, "the public alerts are not approved, so none is running")
        approval["state"] = new
        self._end_public(change, f"{new} by the authority")  # nothing to end when approving
        change.tell("public_alerts_changed", ["authority"], case=False, ambulance=alert["ambulance"], state=words.PUBLIC_STATES[new],
                    data={"alert_id": alert["id"], "state": new})
        change.tell("public_alerts_changed", ["service"], ambulance=alert["ambulance"], state=words.PUBLIC_STATES[new], data={"state": new})
        if new == "approved":
            self._place_area(change, alert)

    def _place_area(self, change, alert, active=None):
        """Starts the area ahead of where the ambulance really is, or moves the running one on. Our estimated route is not
        used. It waits while the direction is unclear, and nothing is warned twice in one trip."""
        case, rule = change.case, self.cfg["public_alert"]
        if alert["public_approval"]["state"] != "approved" or case["driver_step"] != "on_the_way":
            return
        now, hospital = self.now(), self.store.hospitals()[case["receiving"]]
        track = [(p["lat"], p["lon"]) for p in self.store.track(case["id"])
                 if (now - datetime.fromisoformat(p["at"])).total_seconds() < rule["lost_s"]]
        if not track or arrival.metres(track[0], (hospital["lat"], hospital["lon"])) < rule["min_left_m"]:
            return
        found = self.ahead.look(track, active and (active["area"]["lat"], active["area"]["lon"]))
        if not found:
            return
        centre, road, warned = (round(found[0], 5), round(found[1], 5)), found[2], alert.setdefault("warned", [])
        if alert_area.new_share(centre, rule["radius_m"], warned) < rule["min_new_share"]:
            if active and arrival.metres(centre, (active["area"]["lat"], active["area"]["lon"])) > 2 * rule["radius_m"]:
                self._end_public(change, "the road ahead was already warned in this trip")  # it came back the way it went
            return
        warned.append(centre)
        area = {"lat": centre[0], "lon": centre[1], "radius_m": rule["radius_m"]}
        text = words.fill(words.PUBLIC_ALERT, road=road or words.NO_ROAD)
        if active:
            other_road = road != active["road"]
            active.update(area=area, road=road, text=text, moved_at=change.at, moves=active["moves"] + 1, nearest_m=None)
            self.sender.move(active, warned[:-1])
            self._tell_public(change, "public_alert_moved", alert, active, everybody=other_road)
            return
        p = {"id": "PA-" + secrets.token_urlsafe(6), "state": "active", "simulated": True, "label": "SIMULATED", "road": road, "area": area,
             "text": text, "approved_by": alert["public_approval"]["approved_by"], "started_at": change.at, "moved_at": None, "moves": 0,
             "ended_at": None, "end_reason": None, "nearest_m": None}
        p["sent"] = self.sender.start(p, warned[:-1])
        alert["public"].append(p)
        self._tell_public(change, "public_alert_started", alert, p)

    def _follow(self, case, before, here):
        """At each new position: move the area on, start one if none is running, or end one that the ambulance has left behind."""
        alert = case["alert_id"] and self.store.alert(case["alert_id"])
        if not alert or alert["ended_at"] or alert["public_approval"]["state"] != "approved" or case["driver_step"] != "on_the_way":
            return
        change = Change(self, case, "system", "system")
        alert = self._alert_of(change)
        active = next((p for p in alert["public"] if p["state"] == "active"), None)
        self._place_area(change, alert, active)
        if active and active["state"] == "active" and not change.events:  # not moved: is it still ahead?
            centre, radius = (active["area"]["lat"], active["area"]["lon"]), active["area"]["radius_m"]
            far = arrival.metres(centre, here)
            steps = [arrival.along([before, here], arrival.metres(before, here) * k / 10) for k in range(11)] if before and before != here else [here]
            nearest = round(min(active["nearest_m"] or 1e9, *(arrival.metres(centre, p) for p in steps)))
            active["nearest_m"] = nearest
            if nearest <= radius < far:
                self._end_public(change, "the ambulance has passed")
            elif far > nearest + 2 * radius:
                self._end_public(change, "the ambulance went another way")
        if active or change.events:
            change.save()

    # ---- the clock ---------------------------------------------------------------------------

    def tick(self):
        """Called every second: reminders, alerts that have lasted too long, and the SIMULATED ambulances."""
        with self.lock:
            now = self.now()
            for case in self.store.cases(status=OPEN, limit=1000):
                self._alone(self._remind, case, now)
                self._alone(self._driver_late, case, now)
            for case in self.store.cases(status=CONFIRMING, limit=1000):
                self._alone(self._confirming, case, now)
            for alert in self.store.alerts(open_only=True):
                self._alone(self._outlived, alert, now)
        if self.notes:
            self.notes.forget()
        for case_id in list(self.sims):
            self._alone(self._drive, case_id)
        if self.real:
            self._alone(self._forget_places, self.now())

    def _forget_places(self, now):
        """A driver's last place is of no use after some hours, and nobody's business any more."""
        for driver, kept in self.store.duty().items():
            if kept["last"] and (now - datetime.fromisoformat(kept["last"]["at"])).total_seconds() > self.cfg["forget_place_h"] * 3600:
                self.store.save_duty(driver, kept["sharing"], kept["since"], None)

    @staticmethod
    def _alone(work, *args):
        """One bad case must not stop the reminders of the others."""
        try:
            work(*args)
        except Exception as error:  # never the words of the error: they may hold typed text
            print(f"workflow clock, {work.__name__}: {type(error).__name__}", flush=True)

    def _outlived(self, alert, now):
        active, rule = next((p for p in alert["public"] if p["state"] == "active"), None), self.cfg["public_alert"]
        if not active:
            return
        seen = self.store.position(alert["case_id"])
        lost = not seen or now - datetime.fromisoformat(seen["at"]) >= timedelta(seconds=rule["lost_s"])
        if lost or now - datetime.fromisoformat(active["moved_at"] or active["started_at"]) >= timedelta(minutes=rule["max_minutes"]):
            change = Change(self, self.store.case(alert["case_id"]), "system", "system")
            self._end_public(change, "the ambulance position was lost" if lost else "it has not moved for too long")
            change.save()

    def _remind(self, case, now):
        answer = case["answer"]
        since = datetime.fromisoformat(answer["reminded_at"] or answer["asked_at"])
        if answer["state"] != WAITING or case["driver_step"] == "reached_hospital" or answer["reminders"] >= self.cfg["max_reminders"] \
                or (now - since).total_seconds() < self.cfg["hospital_answer_s"]:
            return
        change = Change(self, case, "system", "system")
        answer.update(reminders=answer["reminders"] + 1, reminded_at=change.at)
        change.note("hospital_reminded")
        change.tell("hospital_reminder", ["receiving"], code=case["patient_code"], data={"reminders": answer["reminders"]})
        change.tell("hospital_no_answer", ["sending"], hospital=self.store.hospitals()[case["receiving"]]["name"], data={"reminders": answer["reminders"]})
        change.save()

    def run(self):
        while True:
            started = time.monotonic()
            try:
                self.tick()
            except Exception as error:  # such as a busy database: try again in a second
                print(f"workflow clock: {type(error).__name__}", flush=True)  # never the words of the error: they may hold typed text
            time.sleep(max(0.05, 1 - (time.monotonic() - started)))

    # ---- the SIMULATED ambulance ----------------------------------------------------------------

    def simulate(self, username, role, case_id, action, speed, auto_steps):
        if not self.cfg["demo_mode"]:
            raise Refused(403, "the simulated ambulance is only for demo mode")
        with self.lock:
            case = self._open(username, role, case_id)
            if not case["ambulance"]:
                raise Refused(409, "assign an ambulance first")
            if action == "stop":
                self.sims.pop(case_id, None)
            else:
                self.sims[case_id] = {"speed": speed, "auto": auto_steps, "path": None, "gone": 0.0, "at": time.monotonic(), "waited": 0.0}
            return {"case_id": case_id, "running": case_id in self.sims, "speed": speed, "auto_steps": auto_steps, "simulated": True}

    def _drive(self, case_id):
        with self.lock:
            sim, case = self.sims.get(case_id), self.store.case(case_id)
            if not sim or not case or case["status"] != OPEN or not case["ambulance"]:
                self.sims.pop(case_id, None)
                return
            passed, sim["at"] = time.monotonic() - sim["at"], time.monotonic()
            driver, step = case["ambulance"]["driver"], case["driver_step"]
            if step not in ("started", "on_the_way"):
                sim["waited"] += passed * sim["speed"]
                blocked = self._next(case) == "on_the_way" and case["answer"]["state"] == DECLINED
                if sim["auto"] and sim["waited"] >= 30 and not blocked:  # half a minute at each stop, at normal speed
                    sim.update(waited=0.0, path=None)
                    self.step(driver, "driver", case_id, self._next(case), by="SIMULATED ambulance")
                return
            if case["answer"]["state"] == DECLINED and step == "on_the_way":
                return  # stands still until there is somewhere to go
            target, _ = self._target(case)
            shut = self.arrivals.closed()
            if not sim["path"] or sim["target"] != target["id"] or sim["shut"] != shut:  # a road closed or opened on the way: another way from here
                here, _ = self._here(case)
                found = self.arrivals.between(here, (target["lat"], target["lon"]))
                e = found["estimate"]
                sim.update(path=found["path"], target=target["id"], shut=shut, gone=0.0, long=arrival.length(found["path"]),
                           pace=arrival.length(found["path"]) / max(e["minutes"] * 60, 1))
            sim["gone"] = min(sim["gone"] + sim["pace"] * passed * sim["speed"], sim["long"])
            lat, lon = arrival.along(sim["path"], sim["gone"])
            self.position(driver, "driver", case_id, round(lat, 6), round(lon, 6), simulated=True)
            if sim["gone"] >= sim["long"] and sim["auto"]:
                sim.update(waited=0.0, path=None)
                self.step(driver, "driver", case_id, self._next(case), by="SIMULATED ambulance")

    # ---- times -------------------------------------------------------------------------------------

    def _minutes(self, case, steps):
        """{part: minutes} of the ambulance and the hospital that were used in the end."""
        at = {}
        for s in steps:
            if s["step"] in ("hospital_asked", "hospital_accepted") and s["attempt"] != case["asked"]:
                continue
            if s["step"] in (*STEPS, "ambulance_assigned") and s["attempt"] != case["attempt"]:
                continue
            at[s["step"]] = datetime.fromisoformat(s["at"])
        # the patient is handed over at the first of the two taps; how long the other one takes is not transfer time
        driver, hospital = at.get("handover_done"), at.get("hospital_confirmed")
        if driver or hospital:
            at["handed_over"] = min(t for t in (driver, hospital) if t)
        if hospital and (not driver or hospital < driver):
            at.pop("handover_done", None)
            if driver or "ambulance_freed" in at:
                at["ambulance_done"] = driver or at["ambulance_freed"]
        out = {name: round(max((at[b] - at[a]).total_seconds(), 0) / 60, 2) for name, a, b in PARTS if a in at and b in at}
        if "handed_over" in at:
            out["total"] = round((at["handed_over"] - at["referral_sent"]).total_seconds() / 60, 2)
        return out

    def timeline(self, username, role, case_id):
        case = self._mine(username, role, case_id)
        steps = self.store.steps(case_id)
        minutes = self._minutes(case, steps)
        parts = {k: v for k, v in minutes.items() if k != "total"}
        counted = {k: v for k, v in parts.items() if k not in PAPERWORK}
        return {"case_id": case_id, "patient_code": case["patient_code"], "simulated": case["simulated"],
                "steps": [{k: s[k] for k in ("step", "at", "attempt")} for s in steps],
                "minutes": parts, "total_minutes": minutes.get("total"), "slowest": max(counted, key=counted.get) if counted else None,
                "handover": {"driver_at": case["confirmation"]["driver_at"], "hospital_at": case["confirmation"]["hospital_at"],
                             "state": case["confirmation"]["state"]},
                "note": "Waiting for the hospital and for the ambulance run at the same time, so the parts do not add up to the total. "
                        "After a change, the last hospital and the last ambulance are counted. The total ends at the first of the two taps, the driver's "
                        "or the hospital's; the wait for the other one is shown apart.", "time_saved": None, "time_saved_note": NO_CLAIM}

    def averages(self, username, role):
        """Finished cases only. SIMULATED and real ones are never mixed."""
        column = {"sending_hospital": "sending", "receiving_hospital": "receiving"}.get(role)
        found = self.store.cases(column, column and self.store.org(username), (CLOSED, UNCONFIRMED), limit=1000)
        out = {"time_saved": None, "time_saved_note": NO_CLAIM}
        for name, wanted in (("simulated", True), ("real", False)):
            rows = [self._minutes(c, self.store.steps(c["id"])) for c in found if c["simulated"] is wanted]
            keys = [*(p[0] for p in PARTS), "total"]
            mean = {k: round(sum(v) / len(v), 2) for k in keys if (v := [r[k] for r in rows if k in r])}
            parts = {k: v for k, v in mean.items() if k != "total" and k not in PAPERWORK}
            out[name] = {"cases": len(rows), "average_minutes": mean, "slowest": max(parts, key=parts.get) if parts else None}
        return out

    def _training_row(self, case, change):
        """Clean step times for later training (ML/STEP_DELAY_PLAN.md): no patient code, no text, no user name."""
        steps = self.store.steps(case["id"]) + [{"attempt": a, "step": s, "at": at} for a, s, at, _ in change.steps]
        begun = datetime.fromisoformat(case["created_at"]) + timedelta(minutes=self.service.env.city["utc_offset_minutes"])
        r = case["referral"]
        case["times_ref"] = case["times_ref"] or secrets.token_hex(8)
        return {"case_ref": case["times_ref"], "confirmation": case["confirmation"]["state"], "simulated": case["simulated"], "hour": begun.hour, "weekday": begun.weekday(),
                "month": begun.strftime("%Y-%m"), "priority": r["priority"], "ambulance_type": r["ambulance_type"], "needs": sorted(r["needs"]),
                "sending": case["sending"], "receiving": case["receiving"], "hospitals_asked": case["asked"], "ambulances_used": case["attempt"],
                "eta_at_departure_min": case["eta_at_departure"], "minutes": self._minutes(case, steps)}

    def audit(self, username, role, case_id):
        """The sender sees everything done on its case; the others what their own side did."""
        self._mine(username, role, case_id)
        rows = self.store.audit(case_id)
        if role == "sending_hospital":
            return rows
        if role == "receiving_hospital":
            org = self.store.org(username)
            return [r for r in rows if r["role"] == role and self.store.org(r["actor"]) == org]
        return [r for r in rows if r["role"] == role and (role != "driver" or r["actor"] == username)]

    # ---- live updates ---------------------------------------------------------------------------------

    def moving(self, username, role):
        """The newest position and estimate of every running case this person follows. Not stored as events."""
        with self.lock:
            if not self.seen or self.seen[0] != self.store.version or not timedelta(0) <= self.now() - self.seen[1] < timedelta(seconds=0.5):
                self.seen = self.store.version, self.now(), self._moving_all()  # worked out once for all the screens
            cases, alerts = self.seen[2]
        if role == "authority":
            return [{"type": "position", "alert_id": a["id"], "position": a["position"], "eta": a["eta"]} for a in alerts if a["position"]]
        org = self.store.org(username)
        mine = {"ambulance_service": lambda c: True, "driver": lambda c: c["ambulance"]["driver"] == username, "sending_hospital": lambda c: c["sending"] == org,
                "receiving_hospital": lambda c: c["receiving"] == org and c["answer"]["state"] != DECLINED}[role]
        return [{"type": "position", **said} for case, said in cases if said["position"] and mine(case)]

    def _moving_all(self):
        cases = [(c, self.position_reply(c)) for c in self.store.cases(status=OPEN) if c["ambulance"]]
        return cases, [self.show_alert(a) for a in self.store.alerts(open_only=True)]

    def options(self, role):
        def show(table):
            return [{"id": k, "label": copy.copy(v)} for k, v in table.items()]

        return {"priorities": show(words.PRIORITIES), "needs": show(words.NEEDS), "age_groups": show(words.AGE_GROUPS),
                "ambulance_types": show(words.AMBULANCE_TYPES), "equipment": show(words.EQUIPMENT), "help_kinds": show(words.HELP),
                "checklist_states": show(words.CHECK_STATES), "driver_steps": show(words.STEPS), "city": self.service.env.city["name"],
                "hospital_answer_s": self.cfg["hospital_answer_s"], "demo_mode": self.cfg["demo_mode"],
                "sample_referrals": self.demo["patients"] if self.cfg["demo_mode"] and role == "sending_hospital" else [],
                "text_help": [{"form": form, "field": field, "text": words.PRIVACY} for form, fields in words.FREE_TEXT.items() for field in fields],
                "confirm_remind_s": self.cfg["confirm_remind_s"], "confirm_close_s": self.cfg["confirm_close_s"],
                "driver_remind_s": self.cfg["driver_remind_s"], "driver_late_s": self.cfg["driver_late_s"], "hindi_checked": False}

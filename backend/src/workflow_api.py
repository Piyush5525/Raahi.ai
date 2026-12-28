"""The web layer of the patient transfer workflow, all under /api. All rules are in workflow.py.

After a change here run:  python backend/scripts/make_handoff.py  (and note it in frontend/handoff/CHANGELOG.md).
"""
import asyncio
import contextlib
from typing import Annotated, Any, Literal

from fastapi import Depends, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from api_service import Refused
from workflow_text import PRIVACY

Priority = Literal["critical", "urgent", "stable"]
Need = Literal["icu_bed", "ventilator", "oxygen", "blood", "specialist", "cath_lab", "operation_theatre", "other"]
AgeGroup = Literal["newborn", "child", "teen", "adult", "senior", "unknown"]
AmbulanceType = Literal["basic", "advanced"]
Equipment = Literal["stretcher", "oxygen", "ventilator", "monitor", "blood_box"]
Role = Literal["sending_hospital", "ambulance_service", "driver", "receiving_hospital", "authority", "operator"]
Step = Literal["accepted", "started", "reached_patient", "patient_on_board", "on_the_way", "reached_hospital", "handover_done"]
CheckState = Literal["not_started", "arranging", "ready"]
CaseStatus = Literal["open", "waiting_for_confirmation", "closed", "closed_unconfirmed", "cancelled"]
AiFieldName = Literal["reason", "needs", "other_need", "ambulance_type", "age_group", "contact_person", "note"]
TYPED = PRIVACY["en"]  # said with every field a person types freely in
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


# ---- what is sent -------------------------------------------------------------

class In(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelt field is an error, not silently lost


class LoginIn(In):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class NoteIn(In):
    text: str = Field(max_length=2000, description=TYPED)


class ReadingIn(NoteIn):
    typed: list[AiFieldName] = Field([], max_length=20, description="fields that a person has already touched, also if they emptied them")


class ShortlistIn(In):
    needs: list[Need] = Field(max_length=8)
    case_id: str | None = Field(None, description="leaves out hospitals that declined this case")


class ReferralIn(In):
    priority: Priority
    reason: Line = Field(description=TYPED)
    needs: list[Need] = Field(max_length=8)
    other_need: Short | None = Field(None, description=TYPED)
    age_group: AgeGroup
    ambulance_type: AmbulanceType
    receiving_hospital: str = Field(max_length=64)
    contact_person: Short = Field(description="hospital staff or desk. " + TYPED)
    note: str | None = Field(None, max_length=600, description=TYPED)
    ai_filled: list[AiFieldName] = []
    staff_confirmed: bool = Field(description="true once a member of staff has checked the form")
    request_id: str | None = Field(None, min_length=8, max_length=64, description="made by the screen; the same one never makes two cases")


class AnswerIn(In):
    answer: Literal["accepted", "accepted_with_limits", "declined"]
    reason: str | None = Field(None, max_length=300, description=TYPED)
    limits: str | None = Field(None, max_length=300, description=TYPED)
    cannot_provide: list[Need] = []


class HospitalIn(In):
    receiving_hospital: str = Field(max_length=64)
    reason: str | None = Field(None, max_length=300, description=TYPED)


class ReasonIn(In):
    reason: Line = Field(description=TYPED)


class NotArrivedIn(In):
    note: str | None = Field(None, max_length=300, description=TYPED)


class AssignIn(In):
    ambulance_id: str = Field(max_length=32)
    reason: str | None = Field(None, max_length=300, description="needed only to replace an ambulance. " + TYPED)
    basic_reason: str | None = Field(None, max_length=300, description="needed only to give a basic ambulance to a case that asked for an advanced one. " + TYPED)


class StepIn(In):
    step: Step


class EquipmentIn(In):
    items: dict[Equipment, bool]


class HelpIn(In):
    kind: Literal["breakdown", "medical", "blocked", "other"] = "other"


class PositionIn(In):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    seq: int | None = Field(None, ge=0, le=2 ** 53, description="rising number, for example Date.now(); older ones are ignored")
    age_s: float | None = Field(None, ge=0, le=604_800, allow_inf_nan=False,
                                description="seconds since the phone measured it: (Date.now() - position.timestamp) / 1000. Left out: just now")
    accuracy_m: float | None = Field(None, ge=0, le=100_000, allow_inf_nan=False, description="coords.accuracy, only as the phone gives it")
    speed_kmh: float | None = Field(None, ge=0, le=400, allow_inf_nan=False, description="coords.speed * 3.6, only if the phone gives it")
    heading: float | None = Field(None, ge=0, le=360, allow_inf_nan=False, description="coords.heading, only if the phone gives it")


class ChecklistIn(In):
    status: CheckState
    who: Short | None = Field(None, description="hospital staff or team. " + TYPED)


class GateIn(In):
    gate: Short = Field(description=TYPED)


class AlertIn(In):
    action: Literal["acknowledge", "clearing", "approve_public", "pause_public", "resume_public", "stop_public"]


class SimulateIn(In):
    action: Literal["start", "stop"]
    speed: float = Field(8, ge=1, le=30)
    auto_steps: bool = False


# ---- what comes back ------------------------------------------------------------

class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")  # nothing may leave that is not written down here


class Text(Out):
    en: str
    hi: str


class Hospital(Out):
    id: str
    name: str
    lat: float
    lon: float


class LoginOut(Out):
    token: str
    role: Role
    username: str


class MeOut(Out):
    username: str
    role: Role
    hospital: Hospital | None
    ambulance: str | None


class Option(Out):
    id: str
    label: Text


class TextHelp(Out):
    form: str
    field: str
    text: Text


class OptionsOut(Out):
    priorities: list[Option]
    needs: list[Option]
    age_groups: list[Option]
    ambulance_types: list[Option]
    equipment: list[Option]
    help_kinds: list[Option]
    checklist_states: list[Option]
    driver_steps: list[Option]
    city: Text
    hospital_answer_s: int
    demo_mode: bool
    sample_referrals: list[dict[str, Any]]
    text_help: list[TextHelp] = Field(description="show it beside every field that a person types in")
    confirm_remind_s: int
    confirm_close_s: int
    driver_remind_s: int
    driver_late_s: int
    hindi_checked: bool


class AiStatus(Out):
    state: Literal["idle", "loading", "ready", "off"]
    reason: Literal["failed", "low_memory"] | None
    message: str | None


class AiField(Out):
    value: str | list[Need]
    known: bool
    filled_by: Literal["ai"]
    check: Literal["sure", "please_check"] = Field(description="sure: the note plainly says so, by simple rules. It does not mean correct: staff still confirm")
    why: Literal["medical", "not_found", "not_in_note", "unclear", "orders_in_note"] | None = Field(description="why it must be checked; null when sure")


class NoteOut(Out):
    ai: Literal["ready", "loading", "off"]
    message: str
    fields: dict[str, AiField] | None
    staff_must_choose: list[str]
    staff_must_confirm: bool
    model: str | None


class NoteReading(Out):
    id: str | None = Field(description="ask with this; null when the AI is not there")
    ai: Literal["reading", "ready", "loading", "off"]
    message: str
    seconds: float = Field(description="since the reading began")
    limit_s: int
    fields: dict[str, AiField] | None = Field(description="only fields that no person has touched")
    not_filled: dict[str, AiField] = Field(description="what the AI found for fields that a person has touched. Show it beside them, never fill it in")
    staff_must_choose: list[str]
    staff_must_confirm: bool
    model: str | None


class Estimate(Out):
    label: str
    minutes: float
    minutes_low: float
    minutes_high: float
    distance_m: int
    arrive_at: str
    calculated_at: str
    method: Literal["road_map", "straight_line"]
    how: str
    speed_sources: dict[str, float]
    live_bus_age_min: list[int] | None
    bus_data_until: str | None
    bus_data_age_h: float | None
    to: Literal["pickup", "receiving_hospital"] | None = None
    live_position: bool | None = Field(None, description="only for a case or emergency. false: worked out from an old position, or from none. Say so")


class ShortlistHospital(Hospital):
    matches: bool
    missing: list[Need]
    missing_text: list[Text]
    unknown: list[Need] = Field([], description="the hospital has not said whether it has these: call them. Not the same as missing")
    ask_hospital: list[str]
    status: dict[str, int]
    status_note: str
    estimate: Estimate


class ShortlistOut(Out):
    hospitals: list[ShortlistHospital]
    how: str


class Referral(Out):
    priority: Priority
    reason: str
    needs: list[Need]
    other_need: str | None
    age_group: AgeGroup
    ambulance_type: AmbulanceType
    contact_person: str
    note: str
    ai_filled: list[str]
    confirmed_by: str


class HospitalAnswer(Out):
    state: Literal["waiting", "accepted", "accepted_with_limits", "declined"]
    asked_at: str | None = None
    answered_at: str | None = None
    reason: str | None = None
    limits: str | None = None
    cannot_provide: list[Need] = []
    reminders: int = 0
    reminded_at: str | None = None


class DeclinedBy(Out):
    hospital: Hospital
    reason: str
    at: str


class CaseAmbulance(Out):
    id: str
    type: AmbulanceType
    driver_name: str
    equipment: list[Equipment]
    assigned_at: str


class CheckItem(Out):
    id: str
    label: Text
    status: CheckState
    who: str | None
    updated_at: str | None


class Readiness(Out):
    ready: bool
    missing: list[str]
    missing_text: list[Text]
    entry_gate: str


class EquipmentCheck(Out):
    items: dict[str, bool]
    missing: list[str]
    at: str
    blocks: Literal[False]


class HelpCall(Out):
    kind: str
    at: str
    seen_at: str | None


class PositionInfo(Out):
    lat: float
    lon: float
    at: str
    age_s: int
    stale: bool
    simulated: bool
    accuracy_m: float | None = Field(None, description="as the phone gave it; null if it did not")
    speed_kmh: float | None = None
    heading: float | None = None
    received_at: str | None = Field(None, description="when the server got it; `at` is when the phone measured it")


class Confirmation(Out):
    """The two taps of a handover."""
    state: Literal["waiting", "confirmed", "confirmed_late", "not_confirmed", "not_arrived"] | None = Field(description="null before the driver's tap")
    driver_at: str | None = Field(description="Handover done")
    hospital_at: str | None = Field(description="Patient received")
    reminders: int
    reminded_at: str | None
    not_arrived_at: str | None
    note: str | None


class Release(Out):
    """The hospital has confirmed the patient, but the driver has not tapped "Handover done"."""
    driver_reminded_at: str | None
    service_told_at: str | None = Field(description="from now on the ambulance service may free the ambulance")
    freed_at: str | None
    freed_by: str | None = Field(None, description="ambulance service and sending hospital only")
    reason: str | None = Field(None, description="ambulance service and sending hospital only")


class BasicForAdvanced(Out):
    reason: str
    missing_equipment: list[Equipment]
    confirmed_by: str
    at: str


class HandoverTimes(Out):
    driver_at: str | None
    hospital_at: str | None
    state: str | None


class CaseOut(Out):
    """Fields a role may not see are left out, not null."""
    id: str
    status: CaseStatus
    hospital_answer: HospitalAnswer
    patient_code: str | None = None
    simulated: bool | None = None
    created_at: str | None = None
    updated_at: str | None = None
    closed_at: str | None = None
    cancel_reason: str | None = None
    priority: Priority | None = None
    needs: list[Need] | None = None
    other_need: str | None = None
    ambulance_type: AmbulanceType | None = None
    sending_hospital: Hospital | None = None
    receiving_hospital: Hospital | None = None
    referral: Referral | None = Field(None, description="hospitals only")
    declined: list[DeclinedBy] | None = Field(None, description="sending hospital and ambulance service only")
    ambulance: CaseAmbulance | None = None
    driver_step: Step | None = None
    next_step: Step | None = Field(None, description="driver only")
    next_action: str | None = Field(None, description="the one thing this user should do now")
    equipment_needed: list[Option] | None = Field(None, description="driver only")
    equipment_check: EquipmentCheck | None = None
    help: HelpCall | None = None
    confirmation: Confirmation | None = None
    basic_for_advanced: BasicForAdvanced | None = Field(None, description="not for the driver")
    release: Release | None = Field(None, description="null unless the driver is late with \"Handover done\"")
    checklist: list[CheckItem] | None = None
    readiness: Readiness | None = None
    position: PositionInfo | None = None
    eta: Estimate | None = None
    warnings: list[str] | None = Field(None, description="only in the reply to assign")
    repeated: bool | None = Field(None, description="only in the reply to a step: it had been done already")


class CasesOut(Out):
    cases: list[CaseOut]


class Tracking(Out):
    state: Literal["live", "stale", "off", "never"] = Field(description="off: the driver stopped sharing; never: no place was ever shared")
    age_s: int | None
    accuracy_m: float | None
    connected: bool = Field(description="the driver's screen has a live connection")


class FleetAmbulance(Out):
    id: str
    type: AmbulanceType
    equipment: list[Equipment]
    driver_name: str
    lat: float | None = Field(description="null: nobody knows where it is, because the driver's phone has not shared it")
    lon: float | None
    free: bool
    case_id: str | None
    tracking: Tracking | None = Field(None, description="only in live operation, not in the demo")


class FleetOut(Out):
    ambulances: list[FleetAmbulance]


class FreeAmbulance(FleetAmbulance):
    right_type: bool
    missing_equipment: list[Equipment]
    warnings: list[str]
    estimate: Estimate | None = Field(description="null when nobody knows where the ambulance is")


class FreeOut(Out):
    ambulances: list[FreeAmbulance]


class NavigationOut(Out):
    to: Literal["pickup", "receiving_hospital"]
    hospital: Hospital
    entry_gate: str | None
    google_maps_url: str
    hospital_has_accepted: bool | None


class PositionOut(Out):
    case_id: str
    position: PositionInfo | None
    eta: Estimate | None
    inside_hospital: str | None = Field(None, description="the ambulance is inside the verified edge of the receiving hospital: ask the driver \"are you there?\". Never a step by itself")
    ignored: Literal["older", "jump"] | None = Field(None, description="why the position just sent was not used: older than the last one, or a jump no vehicle can make")


class TimelineStep(Out):
    step: str
    at: str
    attempt: int


class TimelineOut(Out):
    case_id: str
    patient_code: str
    simulated: bool
    steps: list[TimelineStep]
    minutes: dict[str, float]
    total_minutes: float | None
    slowest: str | None
    handover: HandoverTimes
    note: str
    time_saved: None
    time_saved_note: str


class Averages(Out):
    cases: int
    average_minutes: dict[str, float]
    slowest: str | None


class AveragesOut(Out):
    simulated: Averages
    real: Averages
    time_saved: None
    time_saved_note: str


class AuditRow(Out):
    at: str
    actor: str
    role: str
    action: str
    reason: str


class AuditOut(Out):
    entries: list[AuditRow]


class Direction(Out):
    key: str
    text: Text


class RouteArea(Out):
    roads: list[str]
    direction: Direction | None
    note: str


class Area(Out):
    lat: float
    lon: float
    radius_m: int


class Sent(Out):
    channel: str
    simulated: bool
    people_reached: int


class PublicAlert(Out):
    id: str
    state: Literal["active", "ended"]
    simulated: bool
    label: str
    road: str | None
    area: Area
    text: Text
    approved_by: str
    started_at: str
    moved_at: str | None = Field(None, description="when the area last moved on")
    moves: int = Field(0, description="how often this alert has moved on with the ambulance")
    ended_at: str | None
    end_reason: str | None
    sent: Sent
    nearest_m: int | None = None


class PublicApproval(Out):
    state: Literal["not_approved", "approved", "paused", "stopped", "needs_approval"]
    approved_at: str | None
    approved_by: str | None


class AlertOut(Out):
    """What the authority sees: nothing about the patient."""
    id: str
    ambulance: str
    state: Literal["informed", "acknowledged", "clearing"]
    route_area: RouteArea
    informed_at: str
    acknowledged_at: str | None
    clearing_at: str | None
    ended_at: str | None
    public_approval: PublicApproval
    public: list[PublicAlert] = Field(description="the newest last; at most one is active, and its area moves with the ambulance")
    simulated: bool
    position: PositionInfo | None
    eta: Estimate | None


class AlertsOut(Out):
    alerts: list[AlertOut]


class LiveEvent(Out):
    id: int
    type: str
    at: str
    urgent: bool
    text: Text
    data: dict[str, Any]
    simulated: bool
    case_id: str | None = None
    missed: bool | None = Field(None, description="only live, and only true: it happened while you were not connected")


class EventsOut(Out):
    events: list[LiveEvent]
    last_id: int


class SimulateOut(Out):
    case_id: str
    running: bool
    speed: float
    auto_steps: bool
    simulated: bool


PING_S = 5


def add(app, flow, user):
    """Put the workflow's endpoints on the app. user: the dependency that turns a token into (name, role)."""
    service = flow.service

    def only(*roles):
        def check(who=Depends(user)):
            if who[1] not in roles:
                raise Refused(403, f"only for: {', '.join(roles)}")
            return who
        check.roles = roles  # read by backend/scripts/make_handoff.py
        return Depends(check)

    hospital, sender, ambulances, driver, receiver, authority = "receiving_hospital", only("sending_hospital"), only("ambulance_service"), \
        only("driver"), only("receiving_hospital"), only("authority")
    people = only("sending_hospital", "ambulance_service", "driver", hospital)
    anyone = only("sending_hospital", "ambulance_service", "driver", hospital, "authority")

    def path(method, where, reply, **more):
        return getattr(app, method)("/api" + where, response_model=reply, response_model_exclude_unset=True, **more)

    @path("post", "/login", LoginOut)
    def login(body: LoginIn, request: Request):
        return service.login(body.username, body.password, request.client and request.client.host)

    @path("get", "/me", MeOut)
    def me(who=anyone):
        return flow.me(*who)

    @path("get", "/options", OptionsOut)
    def options(who=anyone):
        return flow.options(who[1])

    @path("get", "/ai", AiStatus)
    def ai(who=sender):
        return flow.notes.status()

    @path("post", "/referrals/from-note", NoteOut)
    def from_note(body: NoteIn, who=sender):
        return flow.notes.read(who[0], body.text)

    @path("post", "/referrals/note-readings", NoteReading)
    def start_reading(body: ReadingIn, who=sender):
        return flow.notes.start(who[0], body.text, body.typed)

    @path("get", "/referrals/note-readings/{reading_id}", NoteReading)
    def look_at_reading(reading_id: str, typed: list[AiFieldName] = Query([], max_length=20), who=sender):
        return flow.notes.look(who[0], reading_id, typed)

    @path("post", "/hospitals/shortlist", ShortlistOut)
    def shortlist(body: ShortlistIn, who=sender):
        return flow.shortlist(who[0], body.needs, body.case_id)

    @path("post", "/cases", CaseOut, status_code=201)
    def create(body: ReferralIn, who=sender):
        return flow.create(*who, body.model_dump())

    @path("get", "/cases", CasesOut)
    def cases(status: CaseStatus | None = None, who=people):
        return {"cases": flow.cases(*who, status)}

    @path("get", "/cases/{case_id}", CaseOut)
    def case(case_id: str, who=people):
        with flow.lock:
            return flow.view(flow._mine(*who, case_id), who[1])

    @path("post", "/cases/{case_id}/answer", CaseOut)
    def answer(case_id: str, body: AnswerIn, who=receiver):
        return flow.answer(*who, case_id, body.model_dump())

    @path("post", "/cases/{case_id}/hospital", CaseOut)
    def change_hospital(case_id: str, body: HospitalIn, who=sender):
        return flow.change_hospital(*who, case_id, body.receiving_hospital, body.reason)

    @path("post", "/cases/{case_id}/cancel", CaseOut)
    def cancel(case_id: str, body: ReasonIn, who=sender):
        return flow.cancel(*who, case_id, body.reason)

    @path("get", "/ambulances", FleetOut)
    def fleet(who=ambulances):
        return {"ambulances": flow.fleet()}

    @path("get", "/cases/{case_id}/ambulances", FreeOut)
    def free(case_id: str, who=ambulances):
        return {"ambulances": flow.free_ambulances(*who, case_id)}

    @path("post", "/cases/{case_id}/assign", CaseOut)
    def assign(case_id: str, body: AssignIn, who=ambulances):
        return flow.assign(*who, case_id, body.ambulance_id, body.reason, body.basic_reason)

    @path("post", "/cases/{case_id}/help/seen", CaseOut)
    def help_seen(case_id: str, who=ambulances):
        return flow.help_seen(*who, case_id)

    @path("post", "/cases/{case_id}/free-ambulance", CaseOut)
    def free_ambulance(case_id: str, body: ReasonIn, who=ambulances):
        return flow.free_ambulance(*who, case_id, body.reason)

    @path("post", "/cases/{case_id}/steps", CaseOut)
    def step(case_id: str, body: StepIn, who=driver):
        return flow.step(*who, case_id, body.step)

    @path("post", "/cases/{case_id}/equipment-check", CaseOut)
    def equipment(case_id: str, body: EquipmentIn, who=driver):
        return flow.equipment_check(*who, case_id, body.items)

    @path("post", "/cases/{case_id}/help", CaseOut)
    def ask_help(case_id: str, body: HelpIn, who=driver):
        return flow.ask_help(*who, case_id, body.kind)

    @path("get", "/cases/{case_id}/navigation", NavigationOut)
    def navigation(case_id: str, who=driver):
        return flow.navigation(*who, case_id)

    @path("post", "/cases/{case_id}/position", PositionOut)
    def position(case_id: str, body: PositionIn, who=driver):
        return flow.position(*who, case_id, body.lat, body.lon, body.seq, body.age_s, accuracy_m=body.accuracy_m, speed_kmh=body.speed_kmh, heading=body.heading)

    @path("post", "/cases/{case_id}/checklist/{item_id}", CaseOut)
    def checklist(case_id: str, item_id: str, body: ChecklistIn, who=receiver):
        return flow.checklist(*who, case_id, item_id, body.status, body.who)

    @path("post", "/cases/{case_id}/gate", CaseOut)
    def gate(case_id: str, body: GateIn, who=receiver):
        return flow.gate(*who, case_id, body.gate)

    @path("post", "/cases/{case_id}/received", CaseOut)
    def received(case_id: str, who=receiver):
        return flow.received(*who, case_id)

    @path("post", "/cases/{case_id}/not-arrived", CaseOut)
    def not_arrived(case_id: str, body: NotArrivedIn, who=receiver):
        return flow.not_arrived(*who, case_id, body.note)

    @path("get", "/cases/{case_id}/timeline", TimelineOut)
    def timeline(case_id: str, who=people):
        return flow.timeline(*who, case_id)

    @path("get", "/cases/{case_id}/audit", AuditOut)
    def audit(case_id: str, who=people):
        return {"entries": flow.audit(*who, case_id)}

    @path("get", "/times", AveragesOut)
    def times(who=only("sending_hospital", "ambulance_service", hospital)):
        return flow.averages(*who)

    @path("get", "/alerts", AlertsOut)
    def alerts(open_only: bool = True, who=authority):
        return {"alerts": flow.alerts(open_only)}

    @path("get", "/alerts/{alert_id}", AlertOut)
    def alert(alert_id: str, who=authority):
        return flow.alert(alert_id)

    @path("post", "/alerts/{alert_id}/action", AlertOut)
    def alert_action(alert_id: str, body: AlertIn, who=authority):
        return flow.alert_action(*who, alert_id, body.action)

    @path("get", "/events", EventsOut)
    def events(after: int = Query(0, ge=0, le=2 ** 53), who=anyone):
        found = flow.store.events(flow.inbox(*who), after)
        return {"events": found, "last_id": found[-1]["id"] if found else after}

    @path("post", "/demo/cases/{case_id}/drive", SimulateOut)
    def drive(case_id: str, body: SimulateIn, who=only("ambulance_service", "driver")):
        return flow.simulate(*who, case_id, body.action, body.speed, body.auto_steps)

    @app.websocket("/api/live")
    async def live(socket: WebSocket):
        await socket.accept()
        watched = None  # the driver whose screen this is
        counted = False
        clock = asyncio.get_running_loop().time
        try:
            # the token comes in the first message, not in the address, so it is not written to access logs
            first = await asyncio.wait_for(socket.receive_json(), timeout=5)
            token = str(first.get("token", ""))
            who = await run_in_threadpool(service.who, token)
            box = flow.inbox(*who)
            if box is None:
                raise Refused(403, "this user has no live updates here")
            newest = await run_in_threadpool(flow.store.last_event, box)
            seen = first.get("after")
            seen = newest if seen is None else min(max(int(seen), 0), newest)  # higher than any here: the database was made new
            await socket.send_json({"type": "hello", "last_id": newest})
            sent, beat, looked, version = {}, clock(), 0.0, None
            flow.screen(1)
            counted = True
            if who[1] == "driver":
                watched = who[0]
                flow.arrive(watched, 1)
            while True:
                if clock() - looked >= 1:
                    await run_in_threadpool(service.who, token)  # an expired login ends the stream
                while version != flow.store.version:  # looks only if something was saved, and again until nothing is left
                    before = flow.store.version
                    found = await run_in_threadpool(flow.store.events, box, seen)
                    for event in found:
                        seen = event["id"]
                        await socket.send_json({**event, "missed": True} if seen <= newest else event)
                    version = version if found else before
                if clock() - looked >= 1:
                    looked = clock()
                    if flow.real and who[1] == "ambulance_service":
                        now = await run_in_threadpool(flow.presence)
                        if sent.get("presence") != now:
                            sent["presence"] = now
                            await socket.send_json({"type": "presence", "drivers": now})
                    for moved in await run_in_threadpool(flow.moving, *who):
                        key = moved.get("case_id") or moved.get("alert_id")
                        p = moved["position"]
                        mark = (p["at"], p["stale"], p["age_s"] // 60 if p["stale"] else 0)  # an old one again each minute, with its age
                        if sent.get(key) != mark:
                            sent[key] = mark
                            await socket.send_json(moved)
                if clock() - beat > PING_S:  # lets the screen tell a quiet time from a dead connection
                    beat = clock()
                    await socket.send_json({"type": "ping"})
                try:
                    await asyncio.wait_for(socket.receive_text(), timeout=0.3)  # notices a closed connection
                except TimeoutError:
                    pass
        except (Refused, TimeoutError, ValueError, OverflowError, TypeError, AttributeError, KeyError):
            await socket.close(code=1008)
        except WebSocketDisconnect:
            pass
        except Exception as error:  # never the words of the error: they may hold typed text
            print(f"live updates: {type(error).__name__}", flush=True)
            with contextlib.suppress(Exception):  # said clearly, so that the screen connects again
                await socket.close(code=1011)
        finally:
            if counted:
                flow.screen(-1)
            if watched:
                flow.arrive(watched, -1)

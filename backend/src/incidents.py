"""System 5: group reports into incidents and say what an operator should look at. No database yet.

Incidents are worked out again from every stored report and operator action each time, so the order in which
late reports arrive does not change the answer. Nothing is deleted or averaged.
"""
import itertools
import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import yaml

from reports import Direction, Kind, Passability, Rejected, Report, SourceType, parse, utc

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "reports.yaml"
DECIDERS = ("operator", "authority")  # nobody else can verify, close or reopen
OBSTRUCTIONS = {Kind.ACCIDENT, Kind.BREAKDOWN, Kind.BLOCKAGE, Kind.OTHER}
BEARING = {d: i * 45 for i, d in enumerate(list(Direction)[:8])}


@dataclass(frozen=True)
class Action:
    kind: str  # verify, close, reopen
    report_id: str  # any report of the incident
    actor: str
    role: str
    at: datetime
    why: str


@dataclass
class Incident:
    incident_id: str  # report_id of its earliest report
    reports: list  # every report, including corrected and withdrawn ones
    status: str  # unverified, verified, closed, needs_review, reopened, expired, withdrawn
    road_closed: bool  # True only after an operator or authority closed it, until reopened
    sources: int  # independent sources among the reports that still count
    claims: list  # (report_id, passability) of the claims being compared
    overdue: bool
    priority: str  # high, medium, low, none: a sorting aid, not a probability
    reasons: list
    possible_matches: list  # incident_ids that may be the same event; never merged


def family(kind):
    return "obstruction" if kind in OBSTRUCTIONS else str(kind)


def metres(a, b):
    north = (a.lat - b.lat) * 111_320
    east = (a.lon - b.lon) * 111_320 * math.cos(math.radians((a.lat + b.lat) / 2))
    return math.hypot(north, east)


def fingerprint(note):
    return " ".join(re.sub(r"[^\w]+", " ", note.lower()).split())


class Desk:
    def __init__(self, config=None):
        self.config = config or yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        self.reports: dict[str, Report] = {}
        self.withdrawn: set[str] = set()
        self.actions: list[Action] = []
        self.pinned: set[str] = set()  # decided on: a later correction can add to these, never move them
        self.log: list[dict] = []  # who, when, why: including refused attempts

    # ---- taking reports in -------------------------------------------------

    def submit(self, data):
        """("accepted" | "duplicate" | "rejected", reason)."""
        if data.get("report_id") in self.reports:
            return "duplicate", "report_id already received; ignored"
        try:
            report = parse(data, self.config)
            if report.corrects:
                target = self.reports.get(report.corrects)
                if target is None:
                    raise Rejected("corrects an unknown report")
                if (target.source_type, target.source_id) != (report.source_type, report.source_id):
                    raise Rejected("only the same source can correct a report")
        except Rejected as error:
            self._note("rejected", data.get("report_id"), data.get("source_id"), data.get("source_type"),
                       data.get("received_at"), str(error))
            return "rejected", str(error)
        self.reports[report.report_id] = report
        return "accepted", ""

    def withdraw(self, report_id, actor, role, at, why):
        report = self.reports.get(report_id)
        allowed = report is not None and why.strip() and \
            (role in DECIDERS or (str(report.source_type), report.source_id) == (role, actor))
        self._note("withdraw" if allowed else "refused withdraw", report_id, actor, role, at, why)
        if allowed:
            self.withdrawn.add(report_id)
        return bool(allowed)

    def verify(self, report_id, actor, role, at, why):
        return self._decide("verify", report_id, actor, role, at, why)

    def close(self, report_id, actor, role, at, why):
        return self._decide("close", report_id, actor, role, at, why)

    def reopen(self, report_id, actor, role, at, why):
        return self._decide("reopen", report_id, actor, role, at, why)

    def _decide(self, kind, report_id, actor, role, at, why):
        allowed = role in DECIDERS and report_id in self.reports and bool(why.strip()) and bool(actor.strip())
        self._note(kind if allowed else f"refused {kind}", report_id, actor, role, at, why)
        if allowed:
            when = utc(at, "at")
            incident = next((i for i in self.incidents(when) if any(r.report_id == report_id for r in i.reports)))
            self.pinned |= {r.report_id for r in incident.reports}
            self.actions.append(Action(kind, report_id, actor, role, when, why))
        return allowed

    def _note(self, what, report_id, actor, role, at, why):
        self.log.append({"what": what, "report_id": report_id, "who": actor, "role": role, "when": at, "why": why})

    # ---- grouping ----------------------------------------------------------

    def _decision(self, group):
        """The action in force. Only a reopening undoes a closure; a later verification does not."""
        ids = {r.report_id for r in group}
        mine = sorted((a for a in self.actions if a.report_id in ids), key=lambda a: a.at)
        closing = [a for a in mine if a.kind != "verify"]
        if closing and (closing[-1].kind == "close" or closing[-1] is mine[-1]):
            return closing[-1]
        return mine[-1] if mine else None

    def _compatible(self, report, group):
        """Could this report be about the same event as the group? Says nothing about certainty."""
        anchor = group[0]
        if family(report.type) != family(anchor.type) or metres(report, anchor) > self.config["distance_m"]:
            return False
        roads = {r.road_id for r in group if r.road_id}
        if report.road_id and roads and report.road_id not in roads:
            return False
        for other in group:
            if Direction.UNKNOWN not in (report.direction, other.direction):
                turn = abs(BEARING[report.direction] - BEARING[other.direction]) % 360
                if min(turn, 360 - turn) > self.config["direction_tolerance_deg"]:
                    return False
        decision = self._decision(group)
        if decision and decision.kind == "reopen":
            if report.observed_at > decision.at:
                return False  # after a reopening it is a new event
        elif decision and decision.kind == "close" and report.observed_at >= anchor.observed_at:
            return True  # a closure stays the same incident however long it lasts
        window = timedelta(minutes=self.config["time_window_min"])
        return any(abs(report.observed_at - r.observed_at) <= window for r in group)

    def _groups(self, current):
        """Lists of current reports. Known road and direction first, then unknown road, then unknown direction."""
        def pass_of(r):
            return 2 if r.direction == Direction.UNKNOWN else 0 if r.road_id else 1

        groups = []
        for report in sorted(current, key=lambda r: (pass_of(r), r.observed_at, r.received_at, r.report_id)):
            candidates = [g for g in groups if self._compatible(report, g)]
            if report.direction == Direction.UNKNOWN:  # only a repeat or a copy may join
                candidates = [g for g in candidates if any(self._same_source(report, r) for r in g)]
            elif not report.road_id and len({r.road_id for g in candidates for r in g if r.road_id}) > 1:
                candidates = []  # flyover or the road below? do not guess
            if candidates:
                min(candidates, key=lambda g: metres(report, g[0])).append(report)
            else:
                groups.append([report])
        return groups

    def _copy(self, a, b):
        note = fingerprint(a.note)
        return (SourceType.CAMERA not in (a.source_type, b.source_type)
                and len(note) >= self.config["copy_min_chars"] and note == fingerprint(b.note))

    def _same_source(self, a, b):
        return (a.source_type, a.source_id) == (b.source_type, b.source_id) or self._copy(a, b)

    def _independent(self, reports):
        """Sources after joining repeats and copies."""
        clusters = []
        for report in reports:
            joined = [c for c in clusters if any(self._same_source(report, r) for r in c)]
            merged = [report] + [r for c in joined for r in c]
            clusters = [c for c in clusters if c not in joined] + [merged]
        return len(clusters)

    def _flooding(self):
        """App users who sent more than `count` reports inside `window_min` minutes."""
        limit, window = self.config["flood"]["count"], timedelta(minutes=self.config["flood"]["window_min"])
        times = {}
        for r in self.reports.values():
            if r.source_type == SourceType.APP_USER:
                times.setdefault(r.source_id, []).append(r.received_at)
        return {source for source, seen in times.items()
                if any(b - a <= window for a, b in zip(sorted(seen), sorted(seen)[limit:]))}

    # ---- what each incident means now --------------------------------------

    def incidents(self, now):
        replaced = {r.corrects: r.report_id for r in self.reports.values()
                    if r.corrects and r.corrects not in self.pinned}
        groups = self._groups([r for r in self.reports.values() if r.report_id not in replaced])

        def final(report_id):
            while report_id in replaced:
                report_id = replaced[report_id]
            return report_id

        history = {r.report_id: [] for r in self.reports.values()}
        for old in replaced:
            history[final(old)].append(self.reports[old])
        flooding = self._flooding()
        out = [self._describe(g, [o for r in g for o in history[r.report_id]], now, flooding) for g in groups]
        for (i, a), (j, b) in itertools.combinations(enumerate(groups), 2):
            unsure = any(r.direction == Direction.UNKNOWN or not r.road_id for r in (a[0], b[0]))
            if unsure and (self._compatible(b[0], a) or self._compatible(a[0], b)):
                out[i].possible_matches.append(out[j].incident_id)
                out[j].possible_matches.append(out[i].incident_id)
        order = {"high": 0, "medium": 1, "low": 2, "none": 3}
        return sorted(out, key=lambda x: (order[x.priority], x.incident_id))

    def _describe(self, group, older, now, flooding):
        everything = sorted(group + older, key=lambda r: (r.observed_at, r.report_id))
        decision = self._decision(everything)
        held = [r for r in group if r.report_id not in self.withdrawn]
        ttl = self.config["expire_min"]
        if decision is None:  # only unverified reports expire
            counting = [r for r in held if now - r.observed_at <= timedelta(minutes=ttl[r.type])]
        else:
            counting = held

        claims = {}  # the latest definite claim of each source; a late older report does not override it
        for r in sorted(counting, key=lambda r: (r.observed_at, r.received_at)):
            if r.passability != Passability.UNSURE:
                claims[(r.source_type, r.source_id)] = r
        claims = list(claims.values())

        def overlap(a, b):
            broad = ("all", "unknown")
            return a.vehicle_class in broad or b.vehicle_class in broad or a.vehicle_class == b.vehicle_class

        def disagree(pairs):
            return any(a.passability != b.passability and overlap(a, b) for a, b in pairs)

        closed = bool(decision) and decision.kind == "close"
        if decision and decision.kind == "reopen":
            status = "reopened"
        elif decision:
            later = [r for r in claims if r.observed_at > decision.at]
            if closed:
                status = "needs_review" if any(r.passability != Passability.CLOSED for r in later) else "closed"
            else:
                status = "needs_review" if disagree(itertools.combinations(later, 2)) else "verified"
        elif not held:
            status = "withdrawn"
        elif not counting:
            status = "expired"  # no recent news; this never means the road is open
        else:
            status = "needs_review" if disagree(itertools.combinations(claims, 2)) else "unverified"

        overdue = False
        if decision and decision.kind in ("verify", "close"):  # app reports do not reset this clock
            ids = {r.report_id for r in everything}
            news = [a.at for a in self.actions if a.report_id in ids]
            news += [r.observed_at for r in counting if r.source_type in DECIDERS]
            overdue = now - max(news) > timedelta(minutes=self.config["review_overdue_min"])
        sources = self._independent(counting)
        priority, reasons = self._priority(status, closed, overdue, claims, counting, sources, now, flooding)
        return Incident(min(group, key=lambda r: (r.observed_at, r.report_id)).report_id, everything, status, closed,
                        sources, [(r.report_id, str(r.passability)) for r in claims], overdue, priority, reasons, [])

    def _priority(self, status, closed, overdue, claims, counting, sources, now, flooding):
        weight = self.config["priority"]
        if status in ("withdrawn", "expired"):
            return "none", [f"{status}: nothing current to act on (not confirmation that the road is open)"]
        reasons, points = [], 0
        claimed = {r.passability for r in claims}
        if closed:
            reasons.append("closure verified by an operator or authority")
        elif Passability.CLOSED in claimed:
            points += weight["closure"]
            reasons.append("possible closure reported")
        elif Passability.PARTIAL in claimed:
            points += weight["partial"]
            reasons.append("partial obstruction reported")
        if status == "needs_review":
            points += weight["conflict"]
            reasons.append("reports conflict")
        points += weight["per_source"] * min(sources, weight["max_source_points"])
        reasons.append(f"{sources} independent source(s)")
        if counting:
            age = (now - max(r.observed_at for r in counting)) / timedelta(minutes=1)
            points += weight["seen_10_min"] if age <= 10 else weight["seen_30_min"] if age <= 30 else 0
            reasons.append(f"last seen {max(age, 0):.0f} min ago")
        if overdue:
            reasons.append("overdue for review")
        if closed or overdue:
            return "high", reasons
        if status == "reopened":
            return "low", reasons + ["reopened by an operator or authority"]
        if counting and all(r.source_type == SourceType.APP_USER and r.source_id in flooding for r in counting):
            return "low", reasons + ["only from a source sending unusually many reports"]
        return "high" if points >= weight["high"] else "medium" if points >= weight["medium"] else "low", reasons

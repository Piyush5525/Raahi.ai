"""System 2 stage 3: turn evidence into open / partial / suspected_closed / uncertain.

There is no "closed": an operator confirms that. Only vehicles are seen, so
debris, barricades, water and fallen trees are NOT detected.
"""
OPEN, PARTIAL, SUSPECTED, UNCERTAIN = "open", "partial", "suspected_closed", "uncertain"


def decide(evidence, limits, signal="unknown", faults=(), view="clear"):
    """(status, reason) for this instant, before any smoothing over time."""
    if faults:
        return UNCERTAIN, f"bad camera: {', '.join(faults)}"
    if evidence["observed_s"] < limits["window_s"]:
        return UNCERTAIN, f"too little video: {evidence['observed_s']:.0f} of {limits['window_s']} s"
    if evidence["tracking_poor"]:
        return UNCERTAIN, f"poor tracking: {evidence['short_track_share']:.0%} short tracks"
    zones = evidence["zones"]
    arrivals = sum(z["arrivals"] for z in zones.values())
    demand = arrivals or any(z["queued"] for z in zones.values())  # a standing queue is waiting demand
    if not demand and not any(z["vehicles"] or z["exits"] for z in zones.values()):
        return UNCERTAIN, "no traffic"

    blocked = [n for n, z in zones.items() if z["obstructed"]]
    moving = flowing_zones(zones, limits)
    stopped = sum(z["stopped"] for z in zones.values())
    if signal == "red" and stopped:
        return UNCERTAIN, "stopped vehicles on a red signal"
    if blocked and moving:
        if signal == "unknown" and any(zones[n]["queued"] for n in blocked):
            return UNCERTAIN, (f"queue in {', '.join(blocked)} beside moving traffic, signal unknown: "
                               "could be a red light")
        return PARTIAL, f"obstruction in {', '.join(blocked)}; car-or-larger exits in {', '.join(moving)}"
    since = [z["since_car_exit_s"] for z in zones.values() if z["since_car_exit_s"] is not None]
    no_exit_long = evidence["observed_s"] >= limits["closed_no_exit_s"] and \
        (not since or min(since) >= limits["closed_no_exit_s"])
    if len(blocked) == len(zones) and no_exit_long and demand:
        if signal != "green":
            return UNCERTAIN, f"stopped queue and signal {signal}"
        if view != "clear":
            return UNCERTAIN, f"every zone obstructed, but the view is {view}"
        return SUSPECTED, "possible closure or severe jam - operator check needed"
    if blocked:
        return UNCERTAIN, f"obstruction in {', '.join(blocked)} without enough other evidence"
    if moving:
        parked = [n for n, z in zones.items() if z["parked_only"]]
        note = f"; note: parked vehicle in {', '.join(parked)}, no moving traffic there" if parked else ""
        return OPEN, f"car-or-larger exits in {', '.join(moving)}; no lasting obstruction{note}"
    if stopped and signal != "green":
        return UNCERTAIN, f"stopped vehicles and signal {signal}"
    return UNCERTAIN, "no recent car-or-larger exit"


def flowing_zones(zones, limits):
    """Zones a car-or-larger vehicle has left recently and where nothing is obstructing."""
    return [n for n, z in zones.items() if z["since_car_exit_s"] is not None
            and z["since_car_exit_s"] <= limits["recent_exit_s"] and not z["obstructed"]]


def unusual_stop(evidence, limits, signal="unknown", faults=()):
    """A vehicle drove in, stopped and stayed, while other zones still flow.

    Returns the zone names: a hint for the operator to look. It says nothing about why it stopped.
    Silent for queues, on red, with an unknown signal and any queue, and for vehicles parked from the start.
    """
    zones = evidence["zones"]
    if faults or evidence["tracking_poor"] or evidence["observed_s"] < limits["window_s"] or signal == "red":
        return []
    if signal == "unknown" and any(z["queued"] for z in zones.values()):
        return []
    flowing = flowing_zones(zones, limits)
    return [n for n, z in zones.items()
            if z["stopped_after_arriving"] and z["obstructed"] and not z["queued"]
            and any(other != n for other in flowing)]


class Stabiliser:
    """A new status is published only after it has held for persist_s.

    A bad camera is published at once: an old status must not outlive the view.
    """

    def __init__(self, persist_s):
        self.persist_s = persist_s
        self.status, self.reason = UNCERTAIN, "starting"
        self.candidate, self.since = None, 0.0

    def update(self, t, status, reason, urgent=False):
        if urgent or status == self.status:
            self.status, self.reason, self.candidate = status, reason, None
        else:
            if status != self.candidate:
                self.candidate, self.since = status, t
            if t - self.since >= self.persist_s:
                self.status, self.reason, self.candidate = status, reason, None
            elif self.status == UNCERTAIN:
                self.reason = f"waiting for {status} to last {self.persist_s} s ({reason})"
        return self.status, self.reason


def ambulance_access(status, evidence, limits):
    """likely needs a car-or-larger vehicle to have got through recently."""
    if status == SUSPECTED:
        return "unlikely"
    through = any(z["since_car_exit_s"] is not None and z["since_car_exit_s"] <= limits["recent_exit_s"]
                  for z in evidence["zones"].values())
    return "likely" if status in (OPEN, PARTIAL) and through else "unknown"

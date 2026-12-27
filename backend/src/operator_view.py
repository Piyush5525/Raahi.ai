"""Operator view: incidents that are only POSSIBLE matches are shown on one card. Nothing is merged.

    python backend/src/operator_view.py      # FICTIONAL simulated reports -> backend/results/operator_view_demo.html

Every incident on a card keeps its own reports, sources, status and decisions. An operator decides on an
incident, never on a card.
"""
import html
from datetime import timedelta

from incidents import BEARING, ROOT, metres

ORDER = {"high": 0, "medium": 1, "low": 2, "none": 3}


def first_report(incident):
    return next(r for r in incident.reports if r.report_id == incident.incident_id)


def may_share(a, b, tolerance):
    """Known opposite or crossing directions, and known different roads, never go on one card."""
    for x in a.reports:
        for y in b.reports:
            if x.road_id and y.road_id and x.road_id != y.road_id:
                return False
            if x.direction in BEARING and y.direction in BEARING:
                turn = abs(BEARING[x.direction] - BEARING[y.direction]) % 360
                if min(turn, 360 - turn) > tolerance:
                    return False
    return True


def cards(incidents, config):
    """Lists of incidents. A card is limited by distance and time from its first incident, so links cannot
    chain across a whole road or a whole day."""
    def definite_first(incident):
        report = first_report(incident)
        return (report.direction not in BEARING, not report.road_id, report.observed_at, incident.incident_id)

    window = timedelta(minutes=config["card_window_min"])
    out = []
    for incident in sorted(incidents, key=definite_first):
        report = first_report(incident)
        for card in out:
            anchor = first_report(card[0])
            if (any(other.incident_id in incident.possible_matches for other in card)
                    and metres(report, anchor) <= config["card_distance_m"]
                    and abs(report.observed_at - anchor.observed_at) <= window
                    and all(may_share(incident, other, config["direction_tolerance_deg"]) for other in card)):
                card.append(incident)
                break
        else:
            out.append([incident])
    return sorted(out, key=lambda c: (min(ORDER[i.priority] for i in c), c[0].incident_id))


def render(all_cards, title):
    """A plain HTML page. Everything from a report is escaped."""
    e = html.escape
    body = [f"<h1>{e(title)}</h1><p>Priority is a sorting aid, not a probability. Incidents on one card are only "
            "<b>possible</b> matches: they are not merged, and each is decided on its own.</p>"]
    for number, card in enumerate(all_cards, 1):
        priority = min((i.priority for i in card), key=ORDER.get)
        heading = f"Card {number}: {priority}" + (f" - {len(card)} possible matches" if len(card) > 1 else "")
        body.append(f"<section class='{e(priority)}'><h2>{e(heading)}</h2>")
        for i in card:
            r = first_report(i)
            state = i.status + (" - ROAD CLOSED (verified)" if i.road_closed else "") + \
                (" - REVIEW OVERDUE" if i.overdue else "")
            body.append(f"<div><b>{e(i.incident_id)}</b>: {e(state)}; {i.sources} independent source(s); "
                        f"{e(str(r.type))}, direction {e(str(r.direction))}, road {e(r.road_id or 'unknown')}; "
                        f"{r.lat:.5f}, {r.lon:.5f}<br>{e('; '.join(i.reasons))}<ul>")
            body += [f"<li>{e(x.report_id)} {x.observed_at:%H:%M} UTC {e(str(x.source_type))} says "
                     f"{e(str(x.passability))} {e(x.note)}</li>" for x in i.reports]
            body.append("</ul></div>")
        body.append("</section>")
    style = ("body{font:14px sans-serif;max-width:60em;margin:2em auto}section{border:1px solid #999;"
             "border-left-width:8px;padding:0 1em;margin:1em 0}.high{border-left-color:#c00}"
             ".medium{border-left-color:#e90}h2{font-size:15px}div{border-top:1px dashed #ccc;padding-top:.5em}")
    return f"<!DOCTYPE html><meta charset='utf-8'><title>{e(title)}</title><style>{style}</style>{''.join(body)}"


def main():
    from datetime import datetime, timezone

    from incidents import Desk
    from reports_sim import SEED, make

    desk = Desk()
    for data, _ in make(30, SEED)[0]:
        desk.submit(data)
    found = desk.incidents(datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc))
    grouped = cards(found, desk.config)
    path = ROOT / "results" / "operator_view_demo.html"
    path.write_text(render(grouped, "Raahi.ai operator view - SIMULATED, fictional reports"), encoding="utf-8")
    print(f"{len(found)} incidents on {len(grouped)} cards -> {path}")


if __name__ == "__main__":
    main()

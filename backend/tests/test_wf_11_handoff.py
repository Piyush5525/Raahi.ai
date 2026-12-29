"""Area 11, the handoff against the real server. Expected results: other/docs/backend_test_plan.md."""
import json
import re
import shutil
import subprocess
import sys

import pytest

from wf_world import ROOT, STEPS, line, until, w  # noqa: F401

sys.path.insert(0, str(ROOT / "scripts"))
import make_handoff  # noqa: E402
import workflow_api  # noqa: E402
import workflow_text as words  # noqa: E402

DOCS = ROOT.parent / "frontend" / "handoff"
read = lambda name: (DOCS / name).read_text(encoding="utf-8")
SPEC = json.loads(read("openapi.json"))
CALLS, EVENTS = json.loads(read("examples/calls.json")), json.loads(read("examples/events.json"))
PATHS = {re.sub(r"\{\w+\}", "{}", p): m for p, m in SPEC["paths"].items()}
WS = {"hello": {"type", "last_id"}, "ping": {"type"}}


def operation(name):
    method, path = name.split(" ", 1)
    return PATHS[re.sub(r"\{\w+\}", "{}", path)][method.lower()]


def reply_schema(name, status=200):
    return operation(name)["responses"][str(status)]["content"]["application/json"]["schema"]


def fits(value, schema):
    """Checked with the server's own model of that name, from which the schema is made (first test). It refuses unknown fields."""
    getattr(workflow_api, schema["$ref"].split("/")[-1]).model_validate_json(json.dumps(value), strict=True)


def test_the_files_are_made_from_this_code():
    whole = make_handoff.openapi(make_handoff.app())
    assert whole == SPEC, "run backend/scripts/make_handoff.py"
    assert make_handoff.typescript(whole["components"]["schemas"]) == read("types.ts")


def test_the_real_server_has_exactly_these_endpoints(w):
    real = {f"{next(iter(r.methods))} {r.path}" for r in w.app.routes if getattr(r, "path", "").startswith("/api/") and getattr(r, "methods", None)}
    assert real == {f"{m.upper()} {p}" for p, ms in SPEC["paths"].items() for m in ms}
    assert set(re.findall(r"^## ((?:GET|POST) \S+)$", read("API.md"), re.M)) == real


@pytest.mark.parametrize("name", sorted(CALLS))
def test_every_example_of_a_call_fits(name):
    for call in CALLS[name]:
        if call["status"] < 400:
            fits(call["response"], reply_schema(name, call["status"]))
        else:
            assert set(call["response"]) == {"detail"}
        if call["request"] and call["status"] != 422:
            fits(call["request"], operation(name)["requestBody"]["content"]["application/json"]["schema"])
        if isinstance(call["response"].get("detail"), list):
            assert all(set(e) == {"type", "loc", "msg"} for e in call["response"]["detail"])


def test_every_endpoint_has_an_example():
    assert {re.sub(r"\{\w+\}", "{}", n) for n in CALLS} == {f"{m.upper()} {p}" for p, ms in PATHS.items() for m in ms}


def test_the_example_events_fit():
    fine = {"$ref": "#/components/schemas/LiveEvent"}
    for kind, seen in EVENTS.items():
        if kind in WS:
            assert set(seen["example"]) == WS[kind]
        elif kind == "position":
            fits({k: v for k, v in seen["example"].items() if k not in ("type", "alert_id")} | {"case_id": "x"}, {"$ref": "#/components/schemas/PositionOut"})
        else:
            fits(seen["example"], fine)
            assert seen["example"]["urgent"] is (kind in words.URGENT)


def test_every_event_is_written_down_with_the_right_people_and_urgency():
    table = {k: (who, urgent) for k, who, urgent in re.findall(r"^\| `(\w+)` \| ([\w, ]+) \|.*\| *(yes)? *\|$", read("EVENTS.md"), re.M)}
    table.pop("position", None)
    assert set(table) == set(words.EVENTS)
    assert {k for k, (_, urgent) in table.items() if urgent} == words.URGENT


def test_the_events_the_code_sends_are_the_ones_written_down():
    code = (ROOT / "src" / "workflow.py").read_text(encoding="utf-8")
    named = set(re.findall(r'"(\w+)"', code)) | {f"public_alert_{k}" for k in ("started", "moved", "ended") if re.search(rf"public_alert_{k}|_public_event\([^)]*{k}", code)}
    if """f"hospital_{body['answer']}\"""" in code:  # put together from two parts
        named.add("hospital_accepted_with_limits")
    assert set(words.EVENTS) <= named, set(words.EVENTS) - named
    unknown = {e for e in re.findall(r'\.tell\("(\w+)"', code)} - set(words.EVENTS)
    assert not unknown


ROLES = {"driver": "driver", "sender": "sending_hospital", "receiver": "receiving_hospital", "dispatcher": "ambulance_service", "authority": "authority"}


def test_real_answers_and_live_messages_have_the_written_fields(w):
    """The fields of the real answers, not only of the kept ones; and each user gets only the events written down for their role."""
    case = w.case("patient_on_board")
    with w.live("receiver") as ws, w.live("authority") as police:
        w.act(case, "approve_public")
        w.steps(case, "on_the_way")
        w.drive(case, line(0, 3500, 0, 2500))
        heard = until(ws, "position") + until(police, "position")
        w.steps(case, "handover_done")
        w.post("receiver", f"/cases/{case}/received")
        heard += until(ws, "case_closed")
    for e in heard:
        if e["type"] in WS:
            assert set(e) == WS[e["type"]]
        elif e["type"] == "position":
            assert set(e) - {"case_id", "alert_id"} == {"type", "position", "eta"}
            fits({"case_id": "x", "position": e["position"], "eta": e["eta"]}, {"$ref": "#/components/schemas/PositionOut"})
        else:
            fits(e, {"$ref": "#/components/schemas/LiveEvent"})
    for user, role in ROLES.items():
        for e in w.get(user, "/events")["events"]:
            assert role in make_handoff.SENT[e["type"]][0], (user, e["type"])
    for user in ("sender", "driver", "receiver", "dispatcher"):
        fits(w.get(user, f"/cases/{case}"), reply_schema("GET /api/cases/{case_id}"))


def test_the_kept_answers_have_the_same_fields_as_real_ones(w):
    """An example with a field that is gone, or without one that is new, would lead the screens astray."""
    case = w.case("on_the_way")
    w.drive(case, line(0, 3500, 0, 3400))
    for user in ("sender", "dispatcher", "driver", "receiver"):
        assert set(w.get(user, f"/cases/{case}")) == set(json.loads(read(f"examples/case_for_{user}.json"))), user
    for name, user, real in (("get_events", "sender", "/events"), ("get_options", "sender", "/options"), ("get_alerts", "authority", "/alerts"), ("get_times", "sender", "/times")):
        assert set(w.get(user, real)) == set(json.loads(read(f"examples/{name}.json")))
    position = w.post("driver", f"/cases/{case}/position", w.flow.store.position(case) and {"lat": 28.6, "lon": 77.21, "age_s": 1})
    kept = CALLS["POST /api/cases/{case}/position"][0]["response"]
    assert set(position) == set(kept) and set(position["eta"]) == set(kept["eta"]) and set(position["position"]) == set(kept["position"])


def test_every_address_and_event_in_the_hand_written_pages_exists():
    known = {re.sub(r"\{\w+\}", "{}", n).split(" ")[1] for n in CALLS}
    ends = {p.split("/cases/{}")[-1] for p in known if "/cases/{}" in p}
    for page in ("SCREENS.md", "SETUP.md", "README.md", "CHANGELOG.md"):
        text = read(page)
        for path in re.findall(r"(?:GET|POST) (/api/[\w/{}-]+)", text):
            assert re.sub(r"\{\w+\}", "{}", path) in known, (page, path)
        for end in re.findall(r"\.\.\.(/[\w/{}-]+)", text):
            assert re.sub(r"\{\w+\}", "{}", end) in ends, (page, end)
    options = {o for t in (words.STEPS, words.EVENTS) for o in t}
    fields, code = json.dumps(SPEC), (ROOT / "src" / "workflow.py").read_text(encoding="utf-8")  # the code: values of next_action
    for word in re.findall(r"`([a-z]+(?:_[a-z]+)+)`", read("SCREENS.md")):
        assert word in options or f'"{word}"' in fields or word in fields or f'"{word}"' in code, word


def test_the_newest_version_is_in_the_change_list():
    assert re.search(r"^## (\S+)", read("CHANGELOG.md"), re.M).group(1) == SPEC["info"]["version"]


def test_the_examples_fit_the_typescript_types(tmp_path):
    """The compiler checks each kept answer as if a screen used it, unknown fields included."""
    node, tsc = shutil.which("node"), ROOT.parent / "frontend" / "apps" / "node_modules" / "typescript" / "bin" / "tsc"
    if not node or not tsc.exists():
        pytest.skip("no TypeScript on this computer")
    lines, n = ['import * as T from "./types";'], 0
    for name, kept in CALLS.items():
        for call in kept:
            if call["status"] < 400:
                kind = reply_schema(name, call["status"])["$ref"].split("/")[-1]
                lines.append(f"export const c{n}: T.{kind} = {json.dumps(call['response'], ensure_ascii=False)};")
                n += 1
            if call["request"] and call["status"] != 422 and "$ref" in (asked := operation(name)["requestBody"]["content"]["application/json"]["schema"]):
                lines.append(f"export const c{n}: T.{asked['$ref'].split('/')[-1]} = {json.dumps(call['request'], ensure_ascii=False)};")
                n += 1
    for seen in EVENTS.values():
        lines.append(f"export const c{n}: T.LiveMessage = {json.dumps(seen['example'], ensure_ascii=False)};")
        n += 1
    (tmp_path / "types.ts").write_text(read("types.ts"), encoding="utf-8")
    (tmp_path / "check.ts").write_text("\n".join(lines), encoding="utf-8")
    run = lambda: subprocess.run([node, str(tsc), "--noEmit", "--strict", "--target", "es2022", "--moduleResolution", "bundler", "--module", "es2022", "check.ts"],
                                 cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    done = run()
    assert n > 60 and done.returncode == 0, done.stdout[:1500]
    (tmp_path / "check.ts").write_text("\n".join(lines) + '\nexport const wrong: T.MeOut = {username: 5};', encoding="utf-8")
    assert run().returncode != 0, "the check must notice a mistake"


def test_every_hindi_text_is_on_the_list_for_a_person_to_check():
    page = (ROOT.parent / "other" / "docs" / "hindi_review.md").read_text(encoding="utf-8")

    def pairs(value):
        if isinstance(value, dict) and set(value) == {"en", "hi"}:
            yield value
        elif isinstance(value, dict):
            for v in value.values():
                yield from pairs(v)

    found = [p for name, v in vars(words).items() if not name.startswith("_") for p in pairs(v)]
    assert len(found) > 90
    for p in found:
        assert f"| {p['en']} | {p['hi']} |" in page, p
    for code in ("workflow.py", "alert_area.py", "workflow_api.py", "arrival.py"):
        for en, hi in re.findall(r'two\("([^"]+)",\s*"([^"]+)"\)', (ROOT / "src" / code).read_text(encoding="utf-8")):
            assert f"| {en} | {hi} |" in page, en

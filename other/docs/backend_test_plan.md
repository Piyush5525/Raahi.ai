# Backend test plan: expected results

Written before the tests were run. Tests: `backend/tests/test_wf_*.py` (one file for each area, on a FICTIONAL grid of roads with a clock the test controls)
and `backend/scripts/load_transfers.py` (area 10, real server and real map). The model behind the AI helper is replaced by a stand-in: **no AI accuracy is measured**.

| # | area | expected |
|---|---|---|
| 1 | Access | Without a login, or with a bad one: 401 everywhere except login. Wrong role: 403. Right role but somebody else's case: 404, and nothing changes. A hospital that declined or lost the case, and a replaced driver, get 404 and no new events. The ambulance service sees no reason, note or age; the driver also not why a hospital declined. The authority gets no patient code, case id, hospital, need, reason, age, priority or typed text, in any answer or event. |
| 2 | Order | Only the next driver step is accepted (200). A step already done: 200, `repeated`, nothing saved or sent again. Any other: 409, nothing changes. After cancel or close: 409. The driver cannot leave for, or arrive at, a hospital that has declined. Accept, limits, decline, change, received and "not arrived", each sent twice: one event only. Late: refused with 409, except a late confirmation, which is added to the record. |
| 3 | Same moment | One ambulance never has two open jobs: one 200, one 409. The case always ends in a state that is allowed, every change is in the audit once, and nobody gets a 500. Of two edits of one checklist item, the last one stands and both are recorded; two different items never undo each other. |
| 4 | Position | `age_s` is right and `stale` is true after 30 seconds, for everybody who may see it, in answers and live. Live updates keep telling the age while it is stale. An older position arriving late is ignored, also after a restart. A position measured long ago but sent now is not shown as new. A jump no vehicle can make is not shown until a second position agrees. The arrival estimate says when it does not rest on a live position. Another road than our estimate: accepted, alert area follows. |
| 5 | Restart | After the server is stopped or killed, every case, step, time, event, alert and approval is the same. Reminders that fell due come once, not once for each missed interval, and none that was sent comes again. Nobody has to sign in again. The hospital is always reminded at least once before a case closes unconfirmed. |
| 6 | Connection | Reconnecting with the last event id gives every missed event once, in order, marked `missed`, so that the screen makes one sound at most. The case itself is the latest. A wrong or too high id does no harm. Many missed events (over 200) all come. |
| 7 | Alerts | The authority is told before anybody else. No public area before approval, while paused, after stop, after a decline or a new hospital, after cancel. At most one area at a time. Every alert says SIMULATED, reaches nobody, and no code in the workflow can call, text or alert: only `SimulatedSender` exists and no connection to another computer is made during a whole case. |
| 8 | Privacy | Typed text, names and phone numbers are not in the server's output, the authority's view, links or error answers, also when the server fails inside. A text with a phone number, e-mail, "name:", address or ID is refused. After handover, cancel or replacement no position is left, nor the list of places alerted on the way, which would tell the route too. |
| 9 | Bad input | 422 with the field's name, never 500: empty, too long, wrong type, unknown fields, NaN, huge numbers, broken characters. Hindi and emojis are kept exactly. A note that gives orders cannot set a priority, a hospital or anything the note does not say. AI off, loading, failing, answering rubbish or too slow: a clear message, the form still works, and the rest of the server stays quick. |
| 10 | Load | 20 cases at once, driving, with every user connected: no errors, no lost steps. Normal (median) answer under 0.3 s, 95% under 1 s, slowest under 3 s (ASSUMPTION: my own targets, no written requirement). |
| 11 | Handoff | `openapi.json` is what the server gives. Every endpoint, event and field is documented, and nothing is documented that does not exist. Every example fits the schema and the TypeScript types, and a real answer has the same fields. |

## Results (27 December 2026)

First run: what failed in the code as it was. Last run: after the fixes. No expectation was lowered. Mistakes in the tests themselves were corrected: a login
profile whose empty field is *named* "hospital", 201 not counted as success, reading live messages too early, names of events built from two parts, and a
guessed number of texts.

| # | area | tests | failed at first | now |
|---|---|---|---|---|
| 1 | Access | 49 | 2 (1 was a test mistake) | all pass |
| 2 | Order | 41 | 4 | all pass |
| 3 | Same moment | 121 | 4 | all pass |
| 4 | Position | 15 | 12 | all pass |
| 5 | Restart | 14 | 5 (1 was a test mistake) | all pass |
| 6 | Connection | 14 | 1, and the next test hung | all pass |
| 7 | Alerts | 17 | 0 | all pass |
| 8 | Privacy | 102 | 18 of the first 85, and 16 of 17 added in the review | all pass |
| 9 | Bad input | 107 | 8 of the first 105, and 1 of 2 added in the review | all pass |
| 10 | Load | 9 checks | server overloaded, connections lost | 8 pass; slowest answer under 3 s failed in 2 of 4 runs |
| 11 | Handoff | 45 | 3, all test mistakes | all pass |

The whole suite: 972 tests passed (525 for the workflow, 444 older ones, 3 for the bus speed process). The older browser tests (`e2e`) were not run.

Load, four runs one after the other on the final code or nearly so (seconds):

| run | median | 95% | slowest | tap seen on another screen, median |
|---|---|---|---|---|
| 1 | 0.033 | 0.976 | **3.134** | 0.313 |
| 2 | 0.026 | 0.625 | 2.362 | 0.289 |
| 3 (first route now worked out at the start) | 0.040 | 0.973 | **3.982** | 0.350 |
| 4 | 0.029 | 0.754 | 1.773 | 0.265 |

No call failed, no step or event was lost. The slowest answers are all in the first seconds, when 20 people tap in the same second. The limit of 3 s is
therefore NOT met reliably. Before the fixes: slowest over 30 s, and live connections were lost.

**28 December 2026, after making routes quicker:** slowest 1.98, 2.02, 1.38 and 1.14 s in four runs, so under 3 s each time. 1,538 tests pass.

## Known limits

- If the hospital confirms and the driver never taps "Handover done", the ambulance stays busy until the ambulance service frees it (possible after 10 minutes,
  tests in `backend/tests/test_wf_12_free_ambulance.py`). It is never freed by itself.
- A plain name, without a hint such as "name:", cannot be recognised in typed text.
- The AI was replaced by a stand-in: these tests say nothing about its accuracy.
- Everything ran on one computer with made-up cases. No real phone, mobile network, hospital or ambulance was involved.

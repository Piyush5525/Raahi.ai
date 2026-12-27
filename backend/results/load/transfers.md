# Load: 20 SIMULATED transfers at the same time

27 screens connected live, 1956 calls, positions every 3 s for 60 s, real server and real road map, everything on this one computer. The limits are our own ASSUMPTIONS. Not a measurement of a real network or of real phones. This is ONE run; the slowest answer differs a lot between runs: see docs/backend_test_plan.md.

| | seconds |
|---|---|
| normal answer (median) | 0.029 |
| 95 of 100 answers are faster than | 0.754 |
| slowest answer | 1.773 |
| a driver's tap is on another screen after (median) | 0.265 |
| ... slowest | 2.283 |

| call | number | median | 95% | slowest |
|---|---|---|---|---|
| `POST /api/cases/{id}/assign` | 20 | 1.367 | 1.768 | 1.773 |
| `POST /api/cases/{id}/steps` | 140 | 0.066 | 1.095 | 1.770 |
| `GET /api/cases/{id}` | 895 | 0.024 | 0.419 | 1.761 |
| `GET /api/cases` | 100 | 0.027 | 0.284 | 1.592 |
| `POST /api/cases/{id}/checklist/oxygen` | 20 | 0.099 | 1.549 | 1.573 |
| `POST /api/cases/{id}/position` | 400 | 0.028 | 0.318 | 1.387 |
| `GET /api/cases/{id}/ambulances` | 20 | 0.715 | 1.073 | 1.119 |
| `POST /api/cases/{id}/answer` | 20 | 0.778 | 0.890 | 1.010 |
| `POST /api/cases` | 20 | 0.135 | 0.253 | 0.605 |
| `GET /api/alerts/{id}` | 146 | 0.010 | 0.084 | 0.368 |
| `POST /api/cases/{id}/checklist/icu_bed` | 20 | 0.082 | 0.121 | 0.132 |
| `GET /api/alerts` | 40 | 0.063 | 0.092 | 0.102 |
| `POST /api/alerts/{id}/action` | 20 | 0.065 | 0.092 | 0.095 |
| `POST /api/cases/{id}/received` | 20 | 0.039 | 0.053 | 0.055 |
| `GET /api/cases/{id}/timeline` | 20 | 0.019 | 0.043 | 0.043 |
| `GET /api/events` | 55 | 0.004 | 0.009 | 0.009 |

## Checks

- ok: no call failed
- ok: every case has the 7 driver steps once, in order
- ok: every case is closed
- ok: no live connection was lost
- ok: every event came live, once and in order
- ok: the server reported no error
- ok: normal (median) under 0.3 s
- ok: 95 of 100 faster than under 1.0 s
- ok: slowest under 3.0 s

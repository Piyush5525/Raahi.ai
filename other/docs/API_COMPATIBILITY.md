# API compatibility: the new screens and the server

Checked on 28 December 2026. For the people who build the screens (`frontend/apps`) and the server (`backend/src`).

The new screens were written for a planned API (`frontend/apps/docs/API.md` and `API-HOSPITAL.md`). The real server is older and different: other addresses, other field names, six roles, no patient documents. Nothing was renamed on either side.

**How they are joined:** `packages/shared/src/backend.ts` holds every real address in one class, `Backend`. Two adapters translate it into the shapes that the screens and the phone app already use: `httpApi.ts` (roads, trips) and `httpCare.ts` (hospitals, transfers). The server got five additions under `/v1` and one optional setting. There is no second server and no second transfer database.

Every call needs `Authorization: Bearer <token>`, except the sign-in. A wrong or old token gives 401, a wrong role 403, an old version 409, a bad value 422, too many tries 429.

**State:** W = working, seen in a browser. T = working, checked by automatic tests only. N = not offered.

## Sign-in

| Planned call | Real address | Method | Body | Answer | Who | State |
|---|---|---|---|---|---|---|
| `/auth/login` (phone) | `/api/login` | POST | `username`, `password` | `token`, `role`, `username` | everybody | W |
| `/me` | `/api/me` | GET | | user, role, own hospital or ambulance | everybody | T |
| `/auth/register`, `/auth/google`, `/auth/password*` | none | | | the adapter answers 501 | nobody | N: accounts are made by the owner. The buttons were taken away |

The planned roles `hospital`, `driver` and `reviewer` are too few. `Session.role` still says which kind of screen opens; the new field `Session.account` is the real role and decides the menu.

## Transfers

| Planned call | Real address | Method | Body | Who | State |
|---|---|---|---|---|---|
| `GET /transfers` | `/api/cases` | GET | | both hospitals, dispatcher, driver: only their own | W |
| `POST /transfers`, `/book` | `/api/cases` | POST | priority, reason, needs, age group, ambulance type, receiving hospital, contact, `staff_confirmed`, `request_id` | sending hospital | W |
| `GET /hospitals` | `/api/hospitals/shortlist` | POST | `needs`, `case_id` | sending hospital | W |
| (missing) | `/api/cases/{id}/answer` | POST | `accepted`, `accepted_with_limits` or `declined`, with a reason | receiving hospital | W |
| `/transfers/{id}/needs/{needId}` | `/api/cases/{id}/checklist/{item}` | POST | `status` | receiving hospital | W |
| (missing) | `/api/cases/{id}/gate` | POST | `gate` | receiving hospital | W |
| (missing) | `/api/cases/{id}/received`, `/not-arrived` | POST | note | receiving hospital | W, T |
| (missing) | `/api/cases/{id}/hospital`, `/cancel` | POST | new hospital or reason | sending hospital | T |
| `GET /ambulances` | `/api/ambulances`, `/api/cases/{id}/ambulances` | GET | | dispatcher | W |
| part of `/book` | `/api/cases/{id}/assign` | POST | `ambulance_id`, reasons | dispatcher | W |
| (missing) | `/api/cases/{id}/help/seen`, `/free-ambulance` | POST | reason | dispatcher | W, T |
| `GET /driver/job` | `/api/cases` | GET | | driver | W |
| `POST /driver/job/{id}` | `/api/cases/{id}/steps` | POST | `step` | driver | W |
| `/driver/job/{id}/location` | `/api/cases/{id}/position` | POST | `lat`, `lon`, `seq`, `age_s` | driver | T |
| (missing) | `/api/cases/{id}/equipment-check`, `/help` | POST | items or kind | driver | W |
| (missing) | `/api/cases/{id}/timeline` | GET | | who sees the case | W |
| (missing) | `/api/alerts`, `/api/alerts/{id}/action` | GET, POST | `acknowledge`, `clearing` | authority | W |
| polling every 5 s | `/api/live` | WebSocket | token in the first message | all but the operator | W, also after a lost connection |
| `/patients/lookup`, `/transfers/{id}/patient`, `/documents`, `/document-requests` | none | | | | N: names, phone numbers and documents are never stored. The screens show a patient code |

## Roads and driving

| Planned call | Real address | Method | Difference | Who | State |
|---|---|---|---|---|---|
| `POST /trips` | same | POST | places are `{lat, lon}`; no vehicle class | driver | W |
| `/trips/{id}/location`, `/end` | same | POST | answers with the whole trip, not 204 | driver | W, T |
| `/trips/{id}/route` | `/trips/{id}/detour` | POST | the server makes one offer; `offer_id`, `accept` | driver | T |
| `WS /trips/{id}/events` | same | WebSocket | sends the whole state; the adapter makes single events of it | driver | W |
| `POST /reports` | same | POST | other words for kind and passability; several roads near: `road_id` | driver, operator, authority | W |
| `GET /incidents` | `/incidents?full=true` | GET | `full` is new and optional. It adds the reports, the history and the roads to choose from | operator, authority | W |
| `/incidents/{id}/status` | same | POST | action, one road and one direction; no lanes and no vehicle class, because the server does not know them | operator, authority | W |
| `/incidents/{id}/evidence-requests` | `/incidents/{id}/status` with `request_evidence` | POST | | operator, authority | T |
| `/signals*` | none | | | | N: traffic lights are not in V1. The source code stays |

## New addresses

All are for signed-in users, at most 60 questions a minute for each user.

| Address | Method | For |
|---|---|---|
| `/v1/routes/compare?origin=H001&destination=H002` | GET | up to three ways, with distance, time range, gates and advice. No live traffic in it |
| `/v1/cases/{id}/route` | GET | the line behind the arrival time of a case. Only for people of that case, and nothing about the patient |
| `/v1/simulation/road?lat=&lon=` | GET | the nearest road, once for each direction |
| `/v1/simulation/plan` | POST | ways under made-up events. Keeps nothing and tells nobody |
| `/v1/hospitals`, `/v1/hospitals/features`, `/v1/hospitals/{id}/access/{kind}` | GET, GET, POST | existed already: the five hospitals, 18 map features, access checks by an operator |

## Not compatible, on purpose

- **Phone app** (`apps/mobile`): the adapters fit its types and it passes the type check. Nobody has run it against this server. Its hospital side asks for patient details and documents that the server refuses.
- **Desktop app** (`apps/desktop`): not built. It needs `app://raahi` in `RAAHI_FRONTEND_ORIGINS`.

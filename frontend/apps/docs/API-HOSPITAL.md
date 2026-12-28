# Hospital and driver API guide

All of these are new, so please agree on them before building. The exact types are in `packages/shared/src/care.ts`.
The rules for JSON, times, positions, tokens and errors are the same as in `API.md`.

The session role is `hospital` or `driver`. An administrator creates every account, so there is no public sign-up. Remove or lock `POST /auth/register`.

## Hospital staff

| Call | Body | Returns |
|---|---|---|
| `GET /me` | | `{ hospital, staffName }` |
| `GET /hospitals` | | Hospitals a patient can be sent to, without your own |
| `GET /transfers` | | `{ incoming: Transfer[], outgoing: Transfer[] }`. The apps ask every 5 seconds |
| `POST /patients/lookup` | `{ hospitalId }` | PatientDetails, or `null`. Search only the caller's own hospital |
| `POST /transfers` | PatientDetails | A draft Transfer |
| `PUT /transfers/{id}/patient` | PatientDetails | Transfer |
| `POST /transfers/{id}/documents` | Form data: `kind`, `file` | Transfer |
| `DELETE /transfers/{id}/documents/{documentId}` | | Transfer. Drafts only |
| `POST /transfers/{id}/document-requests` | | 204. Tells the sending hospital |
| `GET /ambulances` | | Free ambulances, nearest first, with `minutesAway` from the caller's hospital |
| `POST /transfers/{id}/book` | `{ toHospitalId, ambulanceId, needIds }` | Transfer |
| `POST /transfers/{id}/needs/{needId}` | `{ ready }` | Transfer |

**The sending hospital chooses the ambulance.** Two hospitals can choose the same one at the same moment, so reserve it in one database transaction. The second request gets **409** with `{ "detail": "That ambulance was just taken. Choose another one." }`.

The server must also check these, even though the apps do:

- Only the sending hospital can edit a patient, add documents or book.
- Only the receiving hospital can mark things ready.
- Booking needs a `consent` document. Reject it with 422 otherwise.
- The receiving hospital sees nothing until the transfer is booked.
- Accept only PDF and image files, up to 20 MB. Check the real file type, not just its name.
- `url` on a document should be a link that expires within minutes. Record who opened what.

`traffic` on a Transfer is optional: `{ parts: [{ fromKm, toKm, level }], simulated, ageS }`. Kilometres count along `geometry`, from its start.

| `level` | Colour | When |
|---|---|---|
| `clear` | green | There is a live speed, and it is at least 60% of the normal speed |
| `slow` | yellow | The live speed is under 60% of normal (`traffic.slow_share` in `backend/config/route.yaml`) |
| `heavy` | red | The live speed is under 35% of normal (`traffic.heavy_share`) |
| `unknown` | indigo | No live speed. A usual or assumed speed is not live, so it is never `clear` |

`simulated: true` must always be shown with the word SIMULATED. `ageS` is the age of the oldest live speed used, or `null`.
This server has no `GET /transfers`. The same `traffic` is in the answer of `GET /v1/cases/{id}/route`, beside `coords`, and `null` when the line follows no road.

`needIds` are the ids in `NEED_OPTIONS`. `status` moves in this order: `draft`, `requested`, `accepted`, `at_pickup`, `on_way`, `arrived`, `done`.

## Ambulance driver

| Call | Body | Returns |
|---|---|---|
| `GET /driver/job` | | DriverJob, or `null`. The app asks every 4 seconds |
| `POST /driver/job/{id}` | `{ step, greenPath? }` | DriverJob |
| `POST /driver/job/{id}/location` | `{ position, accuracyM, timestamp, speedKmh?, heading? }` | 204 |

- `step` is `accept`, `at_pickup`, `left_pickup`, `arrived` or `done`, in that order. Reject anything out of order.
- **Never send a driver the patient's name, readings or documents.** DriverJob has only the two hospitals, the urgency, the times and how many things are ready.
- For turn-by-turn guidance the app also creates a trip with `POST /trips` for each leg: ambulance to pickup, then pickup to hospital. Road alerts and new routes work as in `API.md`.
- After `done`, stop storing positions.

### Signals

`signals` lists the signals ahead, nearest first: `{ junction, position, state }`.

| `state` | Send it when |
|---|---|
| `green` | The traffic authority's system has **confirmed** the signal is green for this ambulance |
| `asked` | You asked for it, but it is not confirmed |
| `unknown` | The feed is missing or old |

Never work out `green` from a timer or a guess. A driver may trust it at a junction.

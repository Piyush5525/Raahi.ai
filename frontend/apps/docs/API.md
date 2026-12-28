# API guide for the backend

The apps call these endpoints. The exact types are in `packages/shared/src/types.ts`.
JSON uses `camelCase`. Times are UTC, such as `2026-12-23T04:30:00Z`. Positions are `[longitude, latitude]`.

- **Doc** = named in the Green Path documents. The bodies below fill in details the documents leave open.
- **New** = not in the documents, but the screens need it. Please agree on these first.

Send the session token as `Authorization: Bearer <token>`. Errors return `{ "detail": "A sentence the user can read" }`.

## Sign in (all new)

| Call | Body | Returns |
|---|---|---|
| `POST /auth/login` | `{ phone, password }` | Session |
| `POST /auth/register` | `{ phone, password }` | Session |
| `POST /auth/google` | `{ idToken }` | Session |
| `POST /auth/password/code` | `{ phone }` | 204 |
| `POST /auth/password/verify` | `{ phone, code }` | `{ resetToken }` |
| `POST /auth/password` | `{ resetToken, password }` | Session |

Session: `{ "token": "...", "name": "Asha", "role": "driver" }`. Operators have the role `reviewer`.

- Check Google's `idToken` on the server.
- Store only hashed passwords (Argon2 or bcrypt).
- Codes should expire within minutes, work once, and be limited in number.
- `/auth/password/code` should answer the same way whether or not the number has an account.
- Registering does not prove that someone owns the number. Consider sending a code there too.

## Trips

| Call | Source | Notes |
|---|---|---|
| `POST /trips` | Doc | `{ origin, destination: Place, vehicleClass }` returns Trip. Use 422 with `Outside Gurugram coverage` when it applies |
| `GET /trips/{id}` | Doc | Returns the latest Trip |
| `POST /trips/{id}/location` | Doc | `{ position, accuracyM, timestamp, speedKmh?, heading? }` returns 204. Ignore older samples |
| `POST /trips/{id}/end` | Doc | 204. Stop storing positions |
| `POST /trips/{id}/route` | New | `{ routeId }` returns Trip. Used when the driver picks another route |

```json
{
  "id": "trip-81", "routeVersion": 1, "activeRouteId": "r1", "routeAvailable": true,
  "destination": { "id": "RAJ", "name": "Rajiv Chowk", "detail": "NH 48", "position": [77.0338, 28.4448], "inCoverage": true },
  "routes": [{
    "id": "r1", "via": "NH 48", "distanceKm": 7.8, "etaMinutes": 13,
    "geometry": [[77.08774, 28.49609], [77.08894, 28.49734], [77.08893, 28.49752]],
    "steps": [{ "maneuver": "straight", "road": "NH 48", "place": "IFFCO Chowk", "atKm": 3.0 }],
    "restrictions": [{ "incidentId": "GP-042", "status": "unknown", "junction": "IFFCO Chowk", "direction": "Westbound", "delayMinutes": 0 }]
  }]
}
```

- `geometry` must follow the real road, bend by bend. The apps draw it as it is, so two points give a straight line across the city.
- `maneuver` is `straight`, `left`, `right` or `arrive`. `atKm` is measured from the start of `geometry`. End every route with an `arrive` step.
- Raise `routeVersion` every time the active route changes.
- The phone checks every point of `position` against the city outline too, but the server must reject routes that leave Gurugram.

## Live updates: `WS /trips/{id}/events` (Doc)

The phone's first message is `{ "type": "auth", "token": "..." }`. Close the connection if it is missing or wrong.

```json
{
  "type": "reroute", "tripId": "trip-81", "incidentId": "GP-042", "incidentVersion": 2, "routeVersion": 2,
  "timestamp": "2026-12-23T04:32:00Z", "status": "closed", "title": "New route active",
  "detail": "Avoiding IFFCO Chowk westbound. Arrival time updated.",
  "spokenMessage": "Road closed ahead. New route active.",
  "segment": [[77.07222, 28.4808], [77.07053, 28.47905], [77.06048, 28.47104]]
}
```

| Case | `type` | Extra fields |
|---|---|---|
| Open, uncertain | `warning` | |
| Partial, heavy traffic | `warning` | `minutesLeft`, and `offer: { routeId, savesMinutes }` if the saving holds. Add that route to the trip first |
| Verified closure | `reroute` | Save the new route **before** sending. The phone fetches `GET /trips/{id}` and speaks only once it has loaded |
| Closure, no legal route | `warning` | `noRoute: true` |
| Reopened | `clearance` | |
| Signal messages | `warning` | `label` such as `Junction delay` or `Signal status`. Use an id such as `signal-IFF` for `incidentId` |

- The phone ignores a repeated or older `incidentVersion` for the same incident, and any older `routeVersion`.
- Send events only for roads still ahead, in the driver's direction.

## Reports: `POST /reports` (Doc)

`{ requestId, position, edgeId?, towards?, kind, passability, observedAt }` returns `{ incidentId, merged }`.

- `kind`: `accident`, `blocked`, `slow_traffic`, `signal_problem`, `unsure`
- `passability`: `all_moving`, `some_blocked`, `none_passing`, `unsure`
- The same `requestId` can arrive twice. Return the first result and do not count it again.

## Dashboard (reviewers only)

| Call | Source | Notes |
|---|---|---|
| `POST /incidents/{id}/status` | Doc | `{ status, vehicleClass, blockedLanes, reason, expectedVersion, freshConfirmation? }` returns Incident |
| `GET /incidents` | New | All current incidents. The dashboard asks every 10 seconds. `path` is the affected stretch along the real road, in the direction of travel |
| `POST /incidents/{id}/evidence-requests` | New | Returns Incident |
| `GET /signals` | New | List of Signal |
| `POST /signals/{id}/status` | New | `{ mode, confirmedBy? }` returns Signal |

- `status` is `open`, `partial`, `closed` or `unknown`. The apps show `unknown` as "Uncertain".
- If `expectedVersion` is not the current version, return **409**. The dashboard reloads the latest decision.
- Reject reopening a closed road without `freshConfirmation: true`.
- Reject the mode `outage` without `confirmedBy`. A missing feed alone cannot confirm a fault.
- Check the reviewer role on the server for every one of these calls.

# Changes to the API

No endpoint, event or field is renamed or removed without a line here. New ones are listed too.

## 1.9.0 (29 December 2026)

No endpoint, event or field was renamed or removed.

- New optional field `steps`: `[{m, turn, road, text?}]`, the turns of a way. `m` counts metres from the start of the way. `turn` is `left`, `right`, `slight left`, `sharp right`, `uturn`, `continue`, `roundabout` or `roundabout:side:exit`. When `text` is there, show it as it is. It is in the routes of `GET /v1/routes/compare` and `POST /v1/routes/plan`, in `routes` and `present` of the simulation, and in `GET /v1/cases/{id}/route`, where it counts from the ambulance and is empty without a way on the road map. These are previews, not checked for ambulances.
- New: `POST /v1/simulator/start` starts the separate simulator on the server's computer. It answers `{started, port}` at once; ask `GET /v1/simulator` until `running` is true.
- New: `POST /v1/simulator/pass` gives `{ticket}`, good once and for a minute. The simulator takes it at its own `POST /v1/simulator/enter`, in place of a second sign-in.
- Times of routes are a little longer, because turns now cost time.

## 1.8.0 (29 December 2026)

No endpoint, event or field was renamed or removed.

- `GET /v1/cases/{id}/route` has a new optional field `traffic`: `{parts: [{fromKm, toKm, level}], simulated, ageS}`, or null without an ambulance. The kilometres count from the ambulance. `level` is `clear`, `slow`, `heavy` or `unknown`. Draw `unknown` in indigo and never in green: nobody measured there. Show the word SIMULATED when `simulated` is true. In Gurugram every part is `unknown` today.

## 1.7.0 (29 December 2026)

No endpoint, event or field was renamed or removed, and nothing under `/api` changed.

**New under `/v1/`** (not in openapi.json, sign-in needed)

- `GET /v1/map/places`: named junctions, stations and stops from OpenStreetMap.
- `GET /v1/map/city` and `GET /v1/map/tiles/{z}/{x}/{y}`: our own detailed map as vector tiles (zoom 9 to 15). `ready: false` means that it was not made on this computer: draw the plain road map then. An empty tile answers 204.
- `GET /v1/simulator` (operator, authority, ambulance service): does the separate simulator run, on which port, and the command to start it.
- `POST /v1/map/open/{kind}` (`google_maps`, `mapbox_map`, `cesium`): ask this before you open one of these maps. 409: it is switched off. 429: today's limit is reached. Show our own map then.
- The owner has Google, Mapbox, Mappls and Cesium switched on now, on their own computer. Without settings they are still off, so keep handling `off`.
- `overview`: more figures, each with a `group`. A figure that nobody can count is null with a reason. Never show it as 0.

**The simulator** is a server of its own (port 8100). Only there `POST /v1/simulation/plan` works; the normal server still answers 403.

- New `kind` values of an event: `accident_closed`, `partial`. New optional fields: `level` (`free`, `moderate`, `heavy`, `severe`), `both`, `reach_m`. New optional field of the question: `since_change_s`.
- New in the answer: `decision` (`choice`: `keep`, `offer`, `must`, `none`, with the numbers behind it) and `delay_s` of each way. `level` of a road is null where nothing was simulated: its traffic is not known.

## 1.6.1 (28 December 2026)

No endpoint, event or field was renamed or removed, and nothing under `/api` changed.

**Zero-cost mode is on by default.** Google, Mapbox, Mappls and Cesium ion are not asked. If you use `/v1/map/config`: `cesium_token` and
`google_maps_key` are null now. The new field `off` says why, for example `{"mapbox": "switched off: ..."}`, and `mapbox_token` is there only for an approved
service. Do not build a token into a page, and start with your own map. Answers of providers can have the new `state` `switched_off`.

**New under `/v1/`** (not in openapi.json)

- `GET /v1/system`: the state of each part (`good`, `caution`, `bad`, `unknown`).
- `GET` and `POST /v1/journeys`, `POST /v1/journeys/{id}/end`, `POST /v1/journeys/{id}/remove`: test journeys without a patient.
- `overview`: each figure has a `group`; new figures `to_check` and `closures`.
- `routes/plan`: `coverage` (`known_pct`, `unknown_pct`, or null when it cannot be measured), `time_kind`, `observed_at` (always null: no provider publishes it).
- `routes/compare`: routes are sorted by time; `chosen` marks the one that the engine takes.

## 1.6.0 (28 December 2026)

No endpoint, event or field was renamed or removed. The server now has two ways to run: **live** (the normal start: no invented beds,
ambulances or patients, records in PostgreSQL) and **demo** (`api_run.py --demo`: as before). Please read the first list if you show these fields.

**May be empty now, in live operation**

- `GET /api/ambulances`: `lat` and `lon` are null until the driver's phone has sent a place. Show "place not known", never a place of your own.
- `GET /api/cases/{id}/ambulances`: `estimate` is null for the same reason.
- `POST /api/hospitals/shortlist`: `matches` is false when nobody has told what a hospital has. The new list `unknown` says for which needs. Show "not known, call them", not "missing".
- `POST /api/alerts/{id}/action`: `approve_public` answers 403 in live operation. No public alert is sent by this prototype.
- `/api/demo/*`, `/v1/simulation/*` and `POST /trips*` answer 403 in live operation.

**New, all optional**

- `POST /api/cases/{id}/position` takes `accuracy_m`, `speed_kmh` and `heading`, and answers `inside_hospital` (true, false, or null when the boundary of the hospital is not verified). Ask the driver; never change the step because of it.
- `position` has `accuracy_m`, `speed_kmh`, `heading` and `received_at`.
- `GET /api/ambulances` has `tracking`: `state` (`live`, `stale`, `off`, `never`), `age_s`, `accuracy_m`, `connected`.
- `/api/live` sends the ambulance service `{"type": "presence", "drivers": {...}}` when a driver's screen connects or goes away. Ignore types that you do not know.
- Addresses under `/v1/` for the new screens (they are not in openapi.json): `overview`, `drivers`, `ambulances`, `driver/location`, `hospital/capacity`, `routes/plan`, `roads/status`, `providers`, `hospitals/boundaries`. See other/docs/FRONTEND_BACKEND_INTEGRATION.md.

## 1.5.2 (28 December 2026)

No endpoint, event or field was renamed, removed or added. Screens made for 1.5.x keep working.

**Repaired**

- `GET /api/cases`: a running case no longer drops off the list when 200 newer cases exist. The list now has every running case and the newest 200 finished ones.
- `next_action` of the receiving hospital: if the ambulance arrives before the hospital has answered, it is now `confirm_received` (show **Patient received**).
  Before it stayed `answer_referral`, though the server refuses an answer then. "Patient has not arrived" still gives 409 until the driver taps "Handover done".
  The reminders to answer stop then too.
- `GET /api/alerts` keeps its order (newest first) when an alert changes.
- `estimate.how` says "No open way found on our road map" or "Very near" where it wrongly said "Outside our road map".

**Better**

- The AI reads a note in 3 to 5 seconds, not 10. It misses fewer needs, and "blood in urine" is no longer a need for blood.
  A CCU, ICCU or HDU bed is written under `other_need`.
- With 20 cases at once the slowest answer is quicker.

## 1.5.1 (28 December 2026)

Folders were moved. No endpoint, event or field changed.

- These pages are now in `frontend/handoff` (before: docs, frontend_handoff). The backend is in `backend`, the settings file is `backend\.env`.
- Start it with `.\.venv\Scripts\python.exe backend\src\api_run.py`. If you take the new copy, move your own `.env` into `backend` and make the road map again (SETUP.md).

## 1.5.0 (27 December 2026)

No endpoint, event or field was renamed or removed. Screens made for 1.4.x keep working.

**New: staff fill in the form while the AI reads**

- `POST /api/referrals/note-readings` answers at once with `ai: "reading"` and an `id`. `GET /api/referrals/note-readings/{reading_id}` tells how far it is.
- Send the fields that staff have touched as `typed`. The AI's values for them are never in `fields`, but apart, in `not_filled`: show them, never fill them in.
- `POST /api/referrals/from-note` stays as it was. Use the new way for the form, because a reading takes about 10 seconds.
- How to do it on the screen: "While the AI reads" in SCREENS.md.

**Changed**

- Platelets, plasma, FFP, PRBC, packed cells and blood units in a note are now `blood` in `needs`, not `other`. Blood pressure, blood test, blood sugar and blood report are not.

## 1.4.1 (27 December 2026)

No endpoint, event or field changed. **No new copy is needed.**

- `POST /api/referrals/from-note`: a ventilator, oxygen, ICU bed, blood, OT, cath lab or special unit that the note names is now filled in even if
  the AI missed it. So `needs` can hold one too many: make it easy to take one away. It is always `please_check`.
- `reason` is `please_check` more often.

## 1.4.0 (27 December 2026)

No endpoint or field was renamed or removed. Screens made for 1.3.0 keep working.

**New: the driver forgets "Handover done"**

- The hospital has confirmed, but the driver has not tapped: after 5 minutes the driver gets `driver_handover_reminder`, after 10
  minutes the ambulance service gets `ambulance_still_busy`, and its `next_action` becomes `free_ambulance`.
- Endpoint `POST /api/cases/{case_id}/free-ambulance` with `{"reason": "..."}`, ambulance service only. The ambulance is never freed by itself.
- Event `ambulance_freed`. Case field `release` (null in most cases): when the driver was reminded, when the service was told,
  when it was freed; `freed_by` and `reason` only for the ambulance service and the sending hospital.
- Such a case is `closed`, but `confirmation.driver_at` stays null. Show "not tapped" there.
- `/api/options`: `driver_remind_s`, `driver_late_s`.

**New: which AI fields to look at**

- Every field in the answer of `POST /api/referrals/from-note` has `check` (`sure` or `please_check`) and `why`. `needs` and
  `other_need` are always `please_check`. `sure` does not mean correct: all fields still need a person.

**Changed**

- When the hospital confirms before the driver taps, the patient transfer ends at the hospital's tap: `handover` and `total_minutes`
  stop there, and the wait for the driver is `minutes.driver_finishes`. The location track is deleted at that tap.
- `cancel` gives 409 once the hospital has confirmed the patient. Hide the Cancel button then (`confirmation.hospital_at`).
- `next_action` of the receiving hospital is null once it has confirmed.

## 1.3.0 (27 December 2026)

After full backend testing. No endpoint or field was renamed or removed.

**Changed: check these if you started with 1.2.0**

- Position: **send `age_s`** (seconds since the phone measured it). Without it the server must believe that the position is new.
  `seq` is now remembered when the server restarts: use `position.timestamp`, never a counter that starts at 1 again.
- Live: events that happened while you were not connected have `missed: true`. Show them, with one sound at most for all together.
- Live: the message `position` is repeated once a minute while the last position is old, with its age.
- The server closes a live connection with code 1011 after an error of its own. Connect again.
- Wrong fields (422): each entry has only `type`, `loc` and `msg`. `input` and `ctx` are gone, because they repeated what was typed.
- `sample_referrals` in `/api/options` is empty for everybody except the sending hospital.
- `reached_hospital` gives 409 while the hospital has declined and no new one is chosen. `next_action` is `wait_for_hospital` then.
- `emergency_started` no longer says that there is a critical patient, only "emergency" and the direction.
- `public_alert_moved` events are deleted when the emergency ends, because together they tell the route.
- The same answer or equipment check sent twice makes no second event.
- After a change of hospital, only the new one hears `basic_ambulance_assigned`.

**New**

- Position answer: `ignored` = `older`, `jump` or null. `eta.live_position`: false when the estimate does not come from a live position.
- `closed_unconfirmed` never comes without at least one reminder before it, also if the server was off.

## 1.2.0 (27 December 2026)

No endpoint or field was renamed or removed.

**Changed: check these if you started with 1.1.0**

- A public alert no longer ends and starts again every few hundred metres. One alert follows the ambulance's real position:
  its `area`, `road` and `text` change while its `id` stays the same. Listen to the new event `public_alert_moved` and
  move the circle; do not play the sound again.
- After `approve_public` or `resume_public` no area starts until the ambulance drives, its direction is clear and the road
  ahead has not been warned yet in this trip. Show "approved, waiting" when there is no `active` alert.
- `end_reason` has new texts. Show it as it is; do not compare it in code.
- Login: after 20 wrong passwords from one device within a minute, 429 for everybody on it. 5 for one user name, as before.

**New**

- Event `public_alert_moved`. Fields `moved_at` and `moves` on a public alert.
- `backend/src/api_run.py --same-wifi`: a phone in the same Wi-Fi can reach the backend. Off unless you ask for it. How to test GPS on a phone: [SETUP.md](SETUP.md#on-a-real-phone).

## 1.1.0 (27 December 2026)

**Changed: check these if you started with 1.0.0**

- `handover_done` no longer closes the case. The case becomes `waiting_for_confirmation`; the hospital closes it with
  `POST /api/cases/{case_id}/received`. `case_closed` now comes after both taps.
- `status` of a case has two new values: `waiting_for_confirmation` and `closed_unconfirmed`. `?status=open` gives neither.
- `POST .../assign` refuses a basic ambulance for an advanced case (422, `detail.needs_field`) until `basic_reason` is sent.
- `approve_public` covers the whole trip and may come before the ambulance leaves. Areas start and end by themselves, so
  `public_alert_started` and `public_alert_ended` come several times. The answer to `approve_public` may have an empty `public`.

**New**

- Endpoints: `POST /api/cases/{case_id}/received`, `POST /api/cases/{case_id}/not-arrived`.
- Alert actions: `pause_public`, `resume_public`. Field `public_approval` on an alert.
- Case fields: `confirmation`, `basic_for_advanced`. `next_action` values: `confirm_received`, `check_not_arrived`.
- Timeline: `handover` with both times, and the part `hospital_confirms` (never counted as the slowest, nor in the total).
- `/api/options`: `text_help`, `confirm_remind_s`, `confirm_close_s`.
- Events: `handover_reminder`, `patient_received`, `patient_not_arrived`, `case_closed_unconfirmed`,
  `basic_ambulance_assigned`, `public_alerts_changed`, `public_approval_needed`.

## 1.0.0 (27 December 2026)

First version. All endpoints in [API.md](API.md) and all events in [EVENTS.md](EVENTS.md).

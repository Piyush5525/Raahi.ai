# Changes to the API

No endpoint, event or field is renamed or removed without a line here. New ones are listed too.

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
- `src/api_run.py --same-wifi`: a phone in the same Wi-Fi can reach the backend. Off unless you ask for it. How to test GPS on a phone: [SETUP.md](SETUP.md#on-a-real-phone).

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

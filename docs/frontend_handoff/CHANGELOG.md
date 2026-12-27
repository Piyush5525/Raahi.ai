# Changes to the API

No endpoint, event or field is renamed or removed without a line here. New ones are listed too.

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

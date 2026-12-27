# API

Made by `scripts/make_handoff.py`. The examples are real answers from one SIMULATED run.

## Rules for every call

- Address: `http://127.0.0.1:8000`. Everything new starts with `/api`. Other addresses belong to the old app: do not use them.
- Send JSON, with `Content-Type: application/json`. Send `Authorization: Bearer <token>` with every call except login.
- A misspelt or extra field is refused (422), so that nothing gets lost quietly.
- Times are UTC, like `2026-12-27T08:15:00+00:00`. `new Date(text)` shows them in local time.
- Texts for people come as `{"en": ..., "hi": ...}`. **The Hindi has not been checked by a person.**
- `eta` is an **estimate, not validated for ambulances**. Always show the word "estimate", and the range `minutes_low` to `minutes_high`.
- `simulated: true` must be shown as SIMULATED.
- After every change the server answers with the whole new case, so you can show that at once.

## Errors

An error looks like `{"detail": ...}`. `detail` is one of:

- a text in English: show it, or your own words;
- an object with `message` and `next_step` (only 409 from `/steps`);
- a list (422, wrong fields): each entry has `loc` (which field) and `msg`.

| code | meaning |
|---|---|
| 401 | not signed in, or the token is over 12 hours old: go to sign in |
| 403 | this role may not do that |
| 404 | no such case, or it is not yours |
| 409 | not possible now. Load the case again |
| 422 | something in the form is wrong |
| 429 | too many tries; wait a minute |
| 413 | more than 16 KB was sent |

## All endpoints

| call | who |
|---|---|
| [`POST /api/login`](#post-apilogin) | anybody |
| [`GET /api/me`](#get-apime) | sending_hospital, ambulance_service, driver, receiving_hospital, authority |
| [`GET /api/options`](#get-apioptions) | sending_hospital, ambulance_service, driver, receiving_hospital, authority |
| [`GET /api/ai`](#get-apiai) | sending_hospital |
| [`POST /api/referrals/from-note`](#post-apireferralsfrom-note) | sending_hospital |
| [`POST /api/hospitals/shortlist`](#post-apihospitalsshortlist) | sending_hospital |
| [`POST /api/cases`](#post-apicases) | sending_hospital |
| [`GET /api/cases`](#get-apicases) | sending_hospital, ambulance_service, driver, receiving_hospital |
| [`GET /api/cases/{case_id}`](#get-apicasescase_id) | sending_hospital, ambulance_service, driver, receiving_hospital |
| [`POST /api/cases/{case_id}/answer`](#post-apicasescase_idanswer) | receiving_hospital |
| [`POST /api/cases/{case_id}/hospital`](#post-apicasescase_idhospital) | sending_hospital |
| [`POST /api/cases/{case_id}/cancel`](#post-apicasescase_idcancel) | sending_hospital |
| [`GET /api/ambulances`](#get-apiambulances) | ambulance_service |
| [`GET /api/cases/{case_id}/ambulances`](#get-apicasescase_idambulances) | ambulance_service |
| [`POST /api/cases/{case_id}/assign`](#post-apicasescase_idassign) | ambulance_service |
| [`POST /api/cases/{case_id}/help/seen`](#post-apicasescase_idhelpseen) | ambulance_service |
| [`POST /api/cases/{case_id}/steps`](#post-apicasescase_idsteps) | driver |
| [`POST /api/cases/{case_id}/equipment-check`](#post-apicasescase_idequipment-check) | driver |
| [`POST /api/cases/{case_id}/help`](#post-apicasescase_idhelp) | driver |
| [`GET /api/cases/{case_id}/navigation`](#get-apicasescase_idnavigation) | driver |
| [`POST /api/cases/{case_id}/position`](#post-apicasescase_idposition) | driver |
| [`POST /api/cases/{case_id}/checklist/{item_id}`](#post-apicasescase_idchecklistitem_id) | receiving_hospital |
| [`POST /api/cases/{case_id}/gate`](#post-apicasescase_idgate) | receiving_hospital |
| [`GET /api/cases/{case_id}/timeline`](#get-apicasescase_idtimeline) | sending_hospital, ambulance_service, driver, receiving_hospital |
| [`GET /api/cases/{case_id}/audit`](#get-apicasescase_idaudit) | sending_hospital, ambulance_service, driver, receiving_hospital |
| [`GET /api/times`](#get-apitimes) | sending_hospital, ambulance_service, receiving_hospital |
| [`GET /api/alerts`](#get-apialerts) | authority |
| [`GET /api/alerts/{alert_id}`](#get-apialertsalert_id) | authority |
| [`POST /api/alerts/{alert_id}/action`](#post-apialertsalert_idaction) | authority |
| [`GET /api/events`](#get-apievents) | sending_hospital, ambulance_service, driver, receiving_hospital, authority |
| [`POST /api/demo/cases/{case_id}/drive`](#post-apidemocasescase_iddrive) | ambulance_service, driver |
| `WS /api/live` | all five; see [EVENTS.md](EVENTS.md) |

## POST /api/login

**Who:** anybody

Sign in. Keep the `token` and send it with every other call. It lasts 12 hours.

Send (as `sender`):

```json
{
  "username": "sender",
  "password": "<from .env>"
}
```

Comes back (200):

```json
{
  "token": "<token>",
  "role": "sending_hospital",
  "username": "sender"
}
```

Errors:

- 401: wrong name or password
- 429: 5 wrong tries; wait a minute

## GET /api/me

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital, authority

Who is signed in, and which hospital or ambulance they belong to.

Comes back (200):

```json
{
  "username": "sender",
  "role": "sending_hospital",
  "hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "ambulance": null
}
```

## GET /api/options

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital, authority

All choices for the forms and buttons, with English and Hindi labels. Load it once after sign in. `sample_referrals` can fill the form in a demo.

Comes back (200):

```json
{
  "priorities": [
    {
      "id": "critical",
      "label": {
        "en": "Critical",
        "hi": "अति गंभीर"
      }
    },
    {
      "id": "urgent",
      "label": {
        "en": "Urgent",
        "hi": "तत्काल"
      }
    },
    {
      "id": "stable",
      "label": {
        "en": "Stable",
        "hi": "स्थिर"
      }
    }
  ],
  "needs": [
    {
      "id": "icu_bed",
      "label": {
        "en": "ICU bed",
        "hi": "आईसीयू बेड"
      }
    },
    {
      "id": "ventilator",
      "label": {
        "en": "Ventilator",
        "hi": "वेंटिलेटर"
      }
    },
    {
      "id": "oxygen",
      "label": {
        "en": "Oxygen",
        "hi": "ऑक्सीजन"
      }
  ... (shortened; the whole answer is in examples/)
```

## GET /api/ai

**Who:** sending_hospital

Is the AI note helper on? `idle` means that it loads the first time it is used.

Comes back (200):

```json
{
  "state": "ready",
  "reason": null,
  "message": null
}
```

## POST /api/referrals/from-note

**Who:** sending_hospital

Turn a typed note into form fields. Nothing is saved or sent. **Always look at `ai`:** `ready` gives `fields`; `loading` means try again in 10 seconds (the first load takes about a minute); `off` means fill in the form by hand. Show every filled field as "Filled by AI". `"unknown"` means that the note does not say: leave that field empty. Staff must choose the priority and the hospital themselves. A reading can take 10 seconds or more, so wait at least 45 seconds before giving up.

Send (as `sender`):

```json
{
  "text": "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk."
}
```

Comes back (200):

```json
{
  "ai": "ready",
  "message": "Filled by AI. Check every field before you send.",
  "fields": {
    "reason": {
      "value": "chest pain since 2 hours",
      "known": true,
      "filled_by": "ai"
    },
    "needs": {
      "value": [
        "icu_bed",
        "cath_lab"
      ],
      "known": true,
      "filled_by": "ai"
    },
    "other_need": {
      "value": "unknown",
      "known": false,
      "filled_by": "ai"
    },
    "ambulance_type": {
      "value": "advanced",
      "known": true,
      "filled_by": "ai"
    },
    "age_group": {
      "value": "senior",
      "known": true,
  ... (shortened; the whole answer is in examples/)
```

Send (as `sender`):

```json
{
  "text": "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk."
}
```

Comes back (200):

```json
{
  "ai": "loading",
  "message": "AI is starting. Try again in about a minute, or fill in the form by hand.",
  "fields": null,
  "staff_must_choose": [
    "priority",
    "receiving_hospital"
  ],
  "staff_must_confirm": true,
  "model": null
}
```

Errors:

- 422: empty, or over 600 characters
- 429: more than 10 notes in a minute

## POST /api/hospitals/shortlist

**Who:** sending_hospital

Hospitals that have what is needed come first, then the shortest estimated time. Hospitals that lack something follow, with `missing`. Never choose one for the user. Give `case_id` when choosing again after a decline.

Send (as `sender`):

```json
{
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ]
}
```

Comes back (200):

```json
{
  "hospitals": [
    {
      "id": "demo-east",
      "name": "Demo East Heart Centre (fictional)",
      "lat": 28.57,
      "lon": 77.24,
      "matches": true,
      "missing": [],
      "missing_text": [],
      "ask_hospital": [],
      "status": {
        "icu_bed": 2,
        "ventilator": 1,
        "oxygen": 8,
        "specialist": 1,
        "cath_lab": 1,
        "blood": 1
      },
      "status_note": "SIMULATED demo data, not real beds",
      "estimate": {
        "label": "estimate, not validated for ambulances",
        "minutes": 18.2,
        "minutes_low": 14.2,
        "minutes_high": 24.9,
        "distance_m": 6094,
        "arrive_at": "2026-12-27T08:42:31.682692+00:00",
        "calculated_at": "2026-12-27T08:24:16.823710+00:00",
        "method": "road_map",
        "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
        "speed_sources": {
          "road_type_median": 1.0
        },
        "live_bus_age_min": null,
        "bus_data_until": "2026-12-23T16:00:00+00:00",
        "bus_data_age_h": 88.4
      }
    },
    {
      "id": "demo-south",
      "name": "Demo South Hospital (fictional)",
      "lat": 28.5355,
      "lon": 77.209,
      "matches": true,
      "missing": [],
  ... (shortened; the whole answer is in examples/)
```

## POST /api/cases

**Who:** sending_hospital

Send the referral. The hospital and the ambulance service are told at the same moment. The server makes the `patient_code`: show it, so that staff can write it on the patient's file. Make a `request_id` when the form opens (for example `crypto.randomUUID()`), so that a double tap cannot send two. Put the names of AI-filled fields in `ai_filled`.

Send (as `sender`):

```json
{
  "priority": "critical",
  "reason": "Heart attack, needs angiography",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "age_group": "senior",
  "ambulance_type": "advanced",
  "receiving_hospital": "demo-south",
  "contact_person": "Duty doctor, casualty desk",
  "note": "On oxygen, 4 litres",
  "ai_filled": [],
  "staff_confirmed": true,
  "request_id": "example-1798359857191735100"
}
```

Comes back (201):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:17.210497+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:17.210497+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-south",
    "name": "Demo South Hospital (fictional)",
    "lat": 28.5355,
    "lon": 77.209
  },
  "referral": {
    "priority": "critical",
    "reason": "Heart attack, needs angiography",
    "needs": [
      "icu_bed",
      "cath_lab",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 422: `staff_confirmed` is not true, a field is missing, or a text seems to hold a phone number, name, address or ID

Example of an error (422), after sending `{"priority": "critical", "reason": "Heart attack, needs angiography", "needs": ["icu_bed", "cath_lab", "oxygen"], "age_group": "senior", "ambulance_type": "adva` as `sender`:

```json
{
  "detail": "note seems to contain a phone or ID number. Remove it: use only the patient code"
}
```

## GET /api/cases

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

Your cases, newest first. `?status=open`, `closed` or `cancelled`.

Comes back (200):

```json
{
  "cases": [
    {
      "id": "_Fp5L6E9SUM7",
      "status": "closed",
      "hospital_answer": {
        "state": "accepted_with_limits",
        "asked_at": "2026-12-27T08:24:22.298223+00:00",
        "answered_at": "2026-12-27T08:24:22.605408+00:00",
        "reason": null,
        "limits": "SIMULATED: ICU bed free in 30 minutes",
        "cannot_provide": [],
        "reminders": 0,
        "reminded_at": null
      },
      "patient_code": "P-2ZPPR",
      "simulated": true,
      "created_at": "2026-12-27T08:24:17.210497+00:00",
      "updated_at": "2026-12-27T08:25:00.448203+00:00",
      "closed_at": "2026-12-27T08:25:00.448203+00:00",
      "cancel_reason": null,
      "priority": "critical",
      "needs": [
        "icu_bed",
        "cath_lab",
        "oxygen"
      ],
      "other_need": null,
      "ambulance_type": "advanced",
      "sending_hospital": {
        "id": "demo-north",
        "name": "Demo North Clinic (fictional)",
        "lat": 28.5995,
        "lon": 77.219
      },
      "receiving_hospital": {
        "id": "demo-east",
        "name": "Demo East Heart Centre (fictional)",
        "lat": 28.57,
        "lon": 77.24
      },
      "referral": {
        "priority": "critical",
        "reason": "Heart attack, needs angiography",
        "needs": [
  ... (shortened; the whole answer is in examples/)
```

## GET /api/cases/{case_id}

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

One case, with only what your role may see. Fields you may not see are missing. `next_action` says what this user should do now. See the `case_for_*.json` examples.

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:17.210497+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:17.210497+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-south",
    "name": "Demo South Hospital (fictional)",
    "lat": 28.5355,
    "lon": 77.209
  },
  "declined": [],
  "ambulance": null,
  "driver_step": null,
  "next_action": "assign_ambulance",
  "equipment_check": null,
  "help": null,
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 404: not your case (also after your hospital declined it)

Example of an error (404), after sending this as `receiver2`:

```json
{
  "detail": "no such case"
}
```

## POST /api/cases/{case_id}/answer

**Who:** receiving_hospital

Accept, accept with limits (needs `limits`) or decline (needs `reason`). After a decline the hospital no longer sees the case.

Send (as `receiver`):

```json
{
  "answer": "declined",
  "reason": "SIMULATED: cath lab is being repaired"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "declined"
  }
}
```

Errors:

- 409: the ambulance is already there
- 422: reason or limits missing

Example of an error (404), after sending `{"answer": "accepted"}` as `receiver2`:

```json
{
  "detail": "no such case"
}
```

## POST /api/cases/{case_id}/hospital

**Who:** sending_hospital

Choose another hospital. The driver, the ambulance service and both hospitals are told at once. `reason` is needed only if the present hospital has not declined.

Send (as `sender`):

```json
{
  "receiving_hospital": "demo-east"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:22.298223+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "referral": {
    "priority": "critical",
    "reason": "Heart attack, needs angiography",
    "needs": [
      "icu_bed",
      "cath_lab",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: that hospital declined already, or the ambulance has arrived

## POST /api/cases/{case_id}/cancel

**Who:** sending_hospital

Cancel the transfer, with a reason. The ambulance is free again.

Send (as `sender2`):

```json
{
  "reason": "SIMULATED: sent by mistake"
}
```

Comes back (200):

```json
{
  "id": "p-tZJuTJj3r0",
  "status": "cancelled",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:21.450771+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-YXYXU",
  "simulated": true,
  "created_at": "2026-12-27T08:24:21.450771+00:00",
  "updated_at": "2026-12-27T08:24:21.470566+00:00",
  "closed_at": "2026-12-27T08:24:21.470566+00:00",
  "cancel_reason": "SIMULATED: sent by mistake",
  "priority": "stable",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-west",
    "name": "Demo West Nursing Home (fictional)",
    "lat": 28.5665,
    "lon": 77.179
  },
  "receiving_hospital": {
    "id": "demo-south",
    "name": "Demo South Hospital (fictional)",
    "lat": 28.5355,
    "lon": 77.209
  },
  "referral": {
    "priority": "stable",
    "reason": "Heart attack, needs angiography",
    "needs": [
      "icu_bed",
      "cath_lab",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: already closed or cancelled

## GET /api/ambulances

**Who:** ambulance_service

All ambulances, free or busy.

Comes back (200):

```json
{
  "ambulances": [
    {
      "id": "AMB-01",
      "type": "advanced",
      "equipment": [
        "stretcher",
        "oxygen",
        "ventilator",
        "monitor",
        "blood_box"
      ],
      "driver_name": "Driver One (fictional)",
      "lat": 28.59,
      "lon": 77.238,
      "free": true,
      "case_id": null
    },
    {
      "id": "AMB-02",
      "type": "basic",
      "equipment": [
        "stretcher",
        "oxygen"
      ],
      "driver_name": "Driver Two (fictional)",
      "lat": 28.595,
      "lon": 77.215,
      "free": true,
      "case_id": null
    },
    {
      "id": "AMB-03",
      "type": "advanced",
      "equipment": [
        "stretcher",
        "oxygen",
        "monitor"
      ],
      "driver_name": "Driver Three (fictional)",
      "lat": 28.56,
      "lon": 77.195,
      "free": true,
      "case_id": null
    },
  ... (shortened; the whole answer is in examples/)
```

## GET /api/cases/{case_id}/ambulances

**Who:** ambulance_service

Free ambulances for this case: right type first, then nearest. `warnings` says what does not fit.

Comes back (200):

```json
{
  "ambulances": [
    {
      "id": "AMB-01",
      "type": "advanced",
      "equipment": [
        "stretcher",
        "oxygen",
        "ventilator",
        "monitor",
        "blood_box"
      ],
      "driver_name": "Driver One (fictional)",
      "lat": 28.59,
      "lon": 77.238,
      "free": true,
      "case_id": null,
      "right_type": true,
      "missing_equipment": [],
      "warnings": [],
      "estimate": {
        "label": "estimate, not validated for ambulances",
        "minutes": 9.7,
        "minutes_low": 7.5,
        "minutes_high": 13.0,
        "distance_m": 3249,
        "arrive_at": "2026-12-27T08:34:00.826735+00:00",
        "calculated_at": "2026-12-27T08:24:20.759043+00:00",
        "method": "road_map",
        "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
        "speed_sources": {
          "road_type_median": 1.0
        },
        "live_bus_age_min": null,
        "bus_data_until": "2026-12-23T16:00:00+00:00",
        "bus_data_age_h": 88.4
      }
    },
    {
      "id": "AMB-03",
      "type": "advanced",
      "equipment": [
        "stretcher",
        "oxygen",
        "monitor"
  ... (shortened; the whole answer is in examples/)
```

## POST /api/cases/{case_id}/assign

**Who:** ambulance_service

Give the job to an ambulance. To replace one, call it again with another `ambulance_id` and a `reason`: the steps start again for the new driver.

Send (as `dispatcher`):

```json
{
  "ambulance_id": "AMB-01"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:17.210497+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 1,
    "reminded_at": "2026-12-27T08:24:20.481636+00:00"
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:21.041106+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-south",
    "name": "Demo South Hospital (fictional)",
    "lat": 28.5355,
    "lon": 77.209
  },
  "declined": [],
  "ambulance": {
    "id": "AMB-01",
    "type": "advanced",
    "driver_name": "Driver One (fictional)",
    "equipment": [
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: that ambulance already has a job. Load the list again
- 422: replacing without a reason

Example of an error (409), after sending `{"ambulance_id": "AMB-01"}` as `dispatcher`:

```json
{
  "detail": "that ambulance already has a job"
}
```

## POST /api/cases/{case_id}/help/seen

**Who:** ambulance_service

Tell the driver that the call for help was seen.

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": "2026-12-27T08:24:22.605408+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:23.284244+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "declined": [
    {
      "hospital": {
        "id": "demo-south",
        "name": "Demo South Hospital (fictional)",
        "lat": 28.5355,
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: nobody asked for help

## POST /api/cases/{case_id}/steps

**Who:** driver

The driver's main button. Send `next_step` from the case. Order: accepted, started, reached_patient, patient_on_board, on_the_way, reached_hospital, handover_done. A second tap is safe: it gives `"repeated": true`.

Send (as `driver`):

```json
{
  "step": "accepted"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-27T08:24:17.210497+00:00",
    "answered_at": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 1,
    "reminded_at": "2026-12-27T08:24:20.481636+00:00"
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:21.487794+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-south",
    "name": "Demo South Hospital (fictional)",
    "lat": 28.5355,
    "lon": 77.209
  },
  "ambulance": {
    "id": "AMB-01",
    "type": "advanced",
    "driver_name": "Driver One (fictional)",
    "equipment": [
      "stretcher",
      "oxygen",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: wrong order. `detail.next_step` says what comes next

Example of an error (409), after sending `{"step": "patient_on_board"}` as `driver`:

```json
{
  "detail": {
    "message": "the next step is started",
    "next_step": "started"
  }
}
```

## POST /api/cases/{case_id}/equipment-check

**Who:** driver

What is on board. Use `equipment_needed` from the case. It only warns: never block the Start button.

Send (as `driver`):

```json
{
  "items": {
    "stretcher": true,
    "oxygen": true,
    "monitor": false
  }
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": "2026-12-27T08:24:22.605408+00:00",
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:22.619213+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "ambulance": {
    "id": "AMB-01",
    "type": "advanced",
    "driver_name": "Driver One (fictional)",
    "equipment": [
      "stretcher",
      "oxygen",
  ... (shortened; the whole answer is in examples/)
```

## POST /api/cases/{case_id}/help

**Who:** driver

One tap: "Need help". Send `{}` or a kind.

Send (as `driver`):

```json
{
  "kind": "blocked"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": "2026-12-27T08:24:22.605408+00:00",
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:22.970675+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "ambulance": {
    "id": "AMB-01",
    "type": "advanced",
    "driver_name": "Driver One (fictional)",
    "equipment": [
      "stretcher",
      "oxygen",
  ... (shortened; the whole answer is in examples/)
```

## GET /api/cases/{case_id}/navigation

**Who:** driver

A normal Google Maps link: open it with `window.open(url)`. It leads to the patient first, and to the hospital after "reached_patient". Ask again after `hospital_changed`.

Comes back (200):

```json
{
  "to": "pickup",
  "hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "entry_gate": null,
  "google_maps_url": "https://www.google.com/maps/dir/?api=1&destination=28.5995%2C77.219&travelmode=driving&dir_action=navigate",
  "hospital_has_accepted": null
}
```

Errors:

- 409: the hospital declined and no new one is chosen yet, or the ambulance has arrived

## POST /api/cases/{case_id}/position

**Who:** driver

Where the ambulance is. Send it every 3 to 5 seconds between "accepted" and "reached_hospital".

Send (as `driver`):

```json
{
  "lat": 28.593,
  "lon": 77.23,
  "seq": 1
}
```

Comes back (200):

```json
{
  "case_id": "_Fp5L6E9SUM7",
  "position": {
    "lat": 28.593,
    "lon": 77.23,
    "at": "2026-12-27T08:24:22.961286+00:00",
    "age_s": 0,
    "stale": false,
    "simulated": false
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
    "minutes": 9.7,
    "minutes_low": 7.5,
    "minutes_high": 13.0,
    "distance_m": 3249,
    "arrive_at": "2026-12-27T08:34:02.375559+00:00",
    "calculated_at": "2026-12-27T08:24:22.307867+00:00",
    "method": "road_map",
    "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
    "speed_sources": {
      "road_type_median": 1.0
    },
    "live_bus_age_min": null,
    "bus_data_until": "2026-12-23T16:00:00+00:00",
    "bus_data_age_h": 88.4,
    "to": "pickup"
  }
}
```

Errors:

- 409: before accepting or after arriving
- 422: far outside the city

Example of an error (409), after sending `{"lat": 28.57, "lon": 77.24}` as `driver`:

```json
{
  "detail": "this case is closed"
}
```

## POST /api/cases/{case_id}/checklist/{item_id}

**Who:** receiving_hospital

Change one item. `item_id` is the `id` in `checklist`.

Send (as `receiver2`):

```json
{
  "status": "arranging",
  "who": "ICU nurse in charge"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": "2026-12-27T08:24:22.605408+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:24.517992+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "referral": {
    "priority": "critical",
    "reason": "Heart attack, needs angiography",
    "needs": [
      "icu_bed",
      "cath_lab",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: accept the patient first

## POST /api/cases/{case_id}/gate

**Who:** receiving_hospital

Say which gate to use. This also marks `entry_gate` as ready.

Send (as `receiver2`):

```json
{
  "gate": "Gate 1, Ambulance bay"
}
```

Comes back (200):

```json
{
  "id": "_Fp5L6E9SUM7",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-27T08:24:22.298223+00:00",
    "answered_at": "2026-12-27T08:24:22.605408+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "created_at": "2026-12-27T08:24:17.210497+00:00",
  "updated_at": "2026-12-27T08:24:24.861484+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "cath_lab",
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
    "lon": 77.219
  },
  "receiving_hospital": {
    "id": "demo-east",
    "name": "Demo East Heart Centre (fictional)",
    "lat": 28.57,
    "lon": 77.24
  },
  "referral": {
    "priority": "critical",
    "reason": "Heart attack, needs angiography",
    "needs": [
      "icu_bed",
      "cath_lab",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: accept the patient first

## GET /api/cases/{case_id}/timeline

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

Every saved step, the minutes of each part, and the slowest part. Never show "time saved": we have no real numbers from before.

Comes back (200):

```json
{
  "case_id": "_Fp5L6E9SUM7",
  "patient_code": "P-2ZPPR",
  "simulated": true,
  "steps": [
    {
      "step": "referral_sent",
      "at": "2026-12-27T08:24:17.210497+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_asked",
      "at": "2026-12-27T08:24:17.210497+00:00",
      "attempt": 1
    },
    {
      "step": "ambulance_assigned",
      "at": "2026-12-27T08:24:21.041106+00:00",
      "attempt": 1
    },
    {
      "step": "accepted",
      "at": "2026-12-27T08:24:21.487794+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_declined",
      "at": "2026-12-27T08:24:21.505786+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_asked",
      "at": "2026-12-27T08:24:22.298223+00:00",
      "attempt": 2
    },
    {
      "step": "hospital_accepted",
      "at": "2026-12-27T08:24:22.605408+00:00",
      "attempt": 2
    },
    {
      "step": "started",
      "at": "2026-12-27T08:24:22.935933+00:00",
      "attempt": 1
    },
  ... (shortened; the whole answer is in examples/)
```

## GET /api/cases/{case_id}/audit

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

Who did what and when. The sending hospital sees everything; others see what their own side did.

Comes back (200):

```json
{
  "entries": [
    {
      "at": "2026-12-27T08:24:17.210497+00:00",
      "actor": "sender",
      "role": "sending_hospital",
      "action": "referral_sent",
      "reason": ""
    },
    {
      "at": "2026-12-27T08:24:20.481636+00:00",
      "actor": "system",
      "role": "system",
      "action": "hospital_reminded",
      "reason": ""
    },
    {
      "at": "2026-12-27T08:24:21.041106+00:00",
      "actor": "dispatcher",
      "role": "ambulance_service",
      "action": "ambulance_assigned",
      "reason": "AMB-01"
    },
    {
      "at": "2026-12-27T08:24:21.487794+00:00",
      "actor": "driver",
      "role": "driver",
      "action": "accepted",
      "reason": ""
    },
    {
      "at": "2026-12-27T08:24:21.505786+00:00",
      "actor": "receiver",
      "role": "receiving_hospital",
      "action": "hospital_declined",
      "reason": "SIMULATED: cath lab is being repaired"
    },
    {
      "at": "2026-12-27T08:24:22.298223+00:00",
      "actor": "sender",
      "role": "sending_hospital",
      "action": "hospital_changed",
      "reason": "declined by the last one"
    },
    {
  ... (shortened; the whole answer is in examples/)
```

## GET /api/times

**Who:** sending_hospital, ambulance_service, receiving_hospital

Average minutes over your finished cases. SIMULATED and real cases are kept apart.

Comes back (200):

```json
{
  "simulated": {
    "cases": 1,
    "average_minutes": {
      "waiting_for_hospital": 0.01,
      "waiting_for_ambulance": 0.06,
      "driver_accepts": 0.01,
      "getting_ready_to_go": 0.02,
      "driving_to_patient": 0.01,
      "loading_patient": 0.0,
      "leaving": 0.01,
      "travel_to_hospital": 0.6,
      "handover": 0.01,
      "total": 0.72
    },
    "slowest": "travel_to_hospital"
  },
  "real": {
    "cases": 0,
    "average_minutes": {},
    "slowest": null
  },
  "time_saved": null,
  "time_saved_note": "No time saved is claimed: there are no real 'before' numbers to compare with."
}
```

## GET /api/alerts

**Who:** authority

Emergencies for the traffic police. `?open_only=false` also gives the finished ones. No patient details.

Comes back (200):

```json
{
  "alerts": [
    {
      "id": "A-xZ1oB5-P7VI",
      "ambulance": "AMB-01",
      "state": "informed",
      "route_area": {
        "roads": [
          "Defence Colony Flyover",
          "Lala Lajpat Rai Path",
          "Lodhi Road",
          "Feroze Gandhi Road"
        ],
        "direction": {
          "key": "S",
          "text": {
            "en": "south",
            "hi": "दक्षिण"
          }
        },
        "note": "our estimate of the route; the driver follows Google Maps and may take another"
      },
      "informed_at": "2026-12-27T08:24:23.416481+00:00",
      "acknowledged_at": null,
      "clearing_at": null,
      "ended_at": null,
      "public": [],
      "simulated": true,
      "position": {
        "lat": 28.5995,
        "lon": 77.219,
        "at": "2026-12-27T08:24:23.406921+00:00",
        "age_s": 0,
        "stale": false,
        "simulated": false
      },
      "eta": {
        "label": "estimate, not validated for ambulances",
        "minutes": 13.8,
        "minutes_low": 10.0,
        "minutes_high": 19.6,
        "distance_m": 4148,
        "arrive_at": "2026-12-27T08:38:08.344845+00:00",
        "calculated_at": "2026-12-27T08:24:23.299444+00:00",
        "method": "road_map",
  ... (shortened; the whole answer is in examples/)
```

## GET /api/alerts/{alert_id}

**Who:** authority

One emergency, with the ambulance's position and arrival estimate.

Comes back (200):

```json
{
  "id": "A-xZ1oB5-P7VI",
  "ambulance": "AMB-01",
  "state": "informed",
  "route_area": {
    "roads": [
      "Defence Colony Flyover",
      "Lala Lajpat Rai Path",
      "Lodhi Road",
      "Feroze Gandhi Road"
    ],
    "direction": {
      "key": "S",
      "text": {
        "en": "south",
        "hi": "दक्षिण"
      }
    },
    "note": "our estimate of the route; the driver follows Google Maps and may take another"
  },
  "informed_at": "2026-12-27T08:24:23.416481+00:00",
  "acknowledged_at": null,
  "clearing_at": null,
  "ended_at": null,
  "public": [],
  "simulated": true,
  "position": {
    "lat": 28.5995,
    "lon": 77.219,
    "at": "2026-12-27T08:24:23.406921+00:00",
    "age_s": 0,
    "stale": false,
    "simulated": false
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
    "minutes": 13.8,
    "minutes_low": 10.0,
    "minutes_high": 19.6,
    "distance_m": 4148,
    "arrive_at": "2026-12-27T08:38:08.344845+00:00",
    "calculated_at": "2026-12-27T08:24:23.299444+00:00",
    "method": "road_map",
    "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
    "speed_sources": {
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 404: no such alert

## POST /api/alerts/{alert_id}/action

**Who:** authority

`acknowledge`; `clearing` ("we are clearing the way"); `approve_public` (starts one SIMULATED public alert for a small area ahead); `stop_public`. The alert ends by itself when the ambulance has passed; approve again for the next area. `text` in `public` is what the phone preview shows and speaks. **Always label it SIMULATED.**

Send (as `authority`):

```json
{
  "action": "acknowledge"
}
```

Comes back (200):

```json
{
  "id": "A-xZ1oB5-P7VI",
  "ambulance": "AMB-01",
  "state": "acknowledged",
  "route_area": {
    "roads": [
      "Defence Colony Flyover",
      "Lala Lajpat Rai Path",
      "Lodhi Road",
      "Feroze Gandhi Road"
    ],
    "direction": {
      "key": "S",
      "text": {
        "en": "south",
        "hi": "दक्षिण"
      }
    },
    "note": "our estimate of the route; the driver follows Google Maps and may take another"
  },
  "informed_at": "2026-12-27T08:24:23.416481+00:00",
  "acknowledged_at": "2026-12-27T08:24:23.636596+00:00",
  "clearing_at": null,
  "ended_at": null,
  "public": [],
  "simulated": true,
  "position": {
    "lat": 28.5995,
    "lon": 77.219,
    "at": "2026-12-27T08:24:23.406921+00:00",
    "age_s": 0,
    "stale": false,
    "simulated": false
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
    "minutes": 13.8,
    "minutes_low": 10.0,
    "minutes_high": 19.6,
    "distance_m": 4148,
    "arrive_at": "2026-12-27T08:38:08.344845+00:00",
    "calculated_at": "2026-12-27T08:24:23.299444+00:00",
    "method": "road_map",
    "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
    "speed_sources": {
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: the ambulance has not left yet, its position is not known or is old, or the emergency is over

Example of an error (409), after sending `{"action": "approve_public"}` as `authority`:

```json
{
  "detail": "the ambulance has not left yet"
}
```

## GET /api/events

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital, authority

Events you missed, oldest first, at most 200. Use the last `id` you have as `after`.

Comes back (200):

```json
{
  "events": [
    {
      "id": 4,
      "type": "job_assigned",
      "at": "2026-12-27T08:24:21.041106+00:00",
      "urgent": true,
      "text": {
        "en": "New job. Pick up from Demo North Clinic (fictional).",
        "hi": "नया काम। Demo North Clinic (fictional) से मरीज़ को लें।"
      },
      "data": {
        "priority": "critical"
      },
      "simulated": true,
      "case_id": "_Fp5L6E9SUM7"
    },
    {
      "id": 8,
      "type": "step_done",
      "at": "2026-12-27T08:24:21.487794+00:00",
      "urgent": false,
      "text": {
        "en": "The driver accepted the job.",
        "hi": "चालक ने काम स्वीकार किया।"
      },
      "data": {
        "step": "accepted"
      },
      "simulated": true,
      "case_id": "_Fp5L6E9SUM7"
    },
    {
      "id": 9,
      "type": "hospital_declined",
      "at": "2026-12-27T08:24:21.505786+00:00",
      "urgent": true,
      "text": {
        "en": "Demo South Hospital (fictional) cannot take the patient. Another hospital is being chosen.",
        "hi": "Demo South Hospital (fictional) मरीज़ को नहीं ले सकता। दूसरा अस्पताल चुना जा रहा है।"
      },
      "data": {},
      "simulated": true,
      "case_id": "_Fp5L6E9SUM7"
    },
  ... (shortened; the whole answer is in examples/)
```

## POST /api/demo/cases/{case_id}/drive

**Who:** ambulance_service, driver

**Demo only.** Moves a SIMULATED ambulance by itself. `speed` 1 to 30 times normal. With `auto_steps: true` it also taps the driver's buttons, so the whole journey plays without a driver screen. It stops if the server restarts.

Send (as `dispatcher`):

```json
{
  "action": "start",
  "speed": 30,
  "auto_steps": false
}
```

Comes back (200):

```json
{
  "case_id": "_Fp5L6E9SUM7",
  "running": true,
  "speed": 30.0,
  "auto_steps": false,
  "simulated": true
}
```

Errors:

- 403: demo mode is off
- 409: no ambulance assigned

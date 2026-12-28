# API

Made by `backend/scripts/make_handoff.py`. The examples are real answers from one SIMULATED run.

## Rules for every call

- Address: `http://127.0.0.1:8000`. Everything new starts with `/api`. Other addresses belong to the old app: do not use them.
- Send JSON, with `Content-Type: application/json`. Send `Authorization: Bearer <token>` with every call except login.
- A misspelt or extra field is refused (422), so that nothing gets lost quietly.
- Times are UTC, like `2026-12-27T08:15:00+00:00`. `new Date(text)` shows them in local time.
- Texts for people come as `{"en": ..., "hi": ...}`. **The Hindi has not been checked by a person.**
- `eta` is an **estimate, not validated for ambulances**. Always show the word "estimate", and the range `minutes_low` to `minutes_high`.
- `simulated: true` must be shown as SIMULATED.
- Beside every field that a person types in, show the text from `text_help` in `/api/options`: "Do not type the patient's name, phone number or address."
- After every change the server answers with the whole new case, so you can show that at once.

## Errors

An error looks like `{"detail": ...}`. `detail` is one of:

- a text in English: show it, or your own words;
- an object with `message` and more: `next_step` (409 from `/steps`), or `needs_field` and `missing_equipment` (422 from `/assign`);
- a list (422, wrong fields): each entry has `type`, `loc` (which field) and `msg`. What was typed is never repeated, because it may be about a patient.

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
| [`POST /api/referrals/note-readings`](#post-apireferralsnote-readings) | sending_hospital |
| [`GET /api/referrals/note-readings/{reading_id}`](#get-apireferralsnote-readingsreading_id) | sending_hospital |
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
| [`POST /api/cases/{case_id}/free-ambulance`](#post-apicasescase_idfree-ambulance) | ambulance_service |
| [`POST /api/cases/{case_id}/steps`](#post-apicasescase_idsteps) | driver |
| [`POST /api/cases/{case_id}/equipment-check`](#post-apicasescase_idequipment-check) | driver |
| [`POST /api/cases/{case_id}/help`](#post-apicasescase_idhelp) | driver |
| [`GET /api/cases/{case_id}/navigation`](#get-apicasescase_idnavigation) | driver |
| [`POST /api/cases/{case_id}/position`](#post-apicasescase_idposition) | driver |
| [`POST /api/cases/{case_id}/checklist/{item_id}`](#post-apicasescase_idchecklistitem_id) | receiving_hospital |
| [`POST /api/cases/{case_id}/gate`](#post-apicasescase_idgate) | receiving_hospital |
| [`POST /api/cases/{case_id}/received`](#post-apicasescase_idreceived) | receiving_hospital |
| [`POST /api/cases/{case_id}/not-arrived`](#post-apicasescase_idnot-arrived) | receiving_hospital |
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
  "state": "off",
  "reason": null,
  "message": "AI is off. Fill in the form by hand."
}
```

## POST /api/referrals/from-note

**Who:** sending_hospital

Turn a typed note into form fields. Nothing is saved or sent. **Always look at `ai`:** `ready` gives `fields`; `loading` means try again in 10 seconds (the first load takes about a minute); `off` means fill in the form by hand. Show every filled field as "Filled by AI". `"unknown"` means that the note does not say: leave that field empty. Staff must choose the priority and the hospital themselves. Each field has `check`: `sure` (the note plainly says so) or `please_check`, with `why`: `medical` (what the patient needs is never `sure`, not even when nothing was found), `not_found` (the AI found nothing: the note may still say it), `not_in_note` (the AI's words are not in the note, so they were left out), `unclear`, or `orders_in_note` (the note seems to give the AI orders). `sure` comes from simple rules and **does not mean correct**: staff check every field. A reading can take 10 seconds or more, so wait at least 45 seconds before giving up.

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
      "filled_by": "ai",
      "check": "sure",
      "why": null
    },
    "needs": {
      "value": [
        "icu_bed",
        "cath_lab"
      ],
      "known": true,
      "filled_by": "ai",
      "check": "please_check",
      "why": "medical"
    },
    "other_need": {
      "value": "unknown",
      "known": false,
      "filled_by": "ai",
      "check": "please_check",
      "why": "medical"
    },
    "ambulance_type": {
      "value": "advanced",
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

Send (as `sender`):

```json
{
  "text": "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk."
}
```

Comes back (200):

```json
{
  "ai": "off",
  "message": "AI is off. Fill in the form by hand.",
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

## POST /api/referrals/note-readings

**Who:** sending_hospital

**Use this one for the form.** The same reading, but it answers at once with `ai: "reading"` and an `id`, so that staff can fill in the form meanwhile. `typed` lists the fields that staff have already touched. Then ask once a second with `GET /api/referrals/note-readings/{reading_id}`. With `loading` or `off` there is no `id`: the same meaning as in `from-note`. Nothing is saved or sent.

Send (as `sender`):

```json
{
  "text": "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk.",
  "typed": []
}
```

Comes back (200):

```json
{
  "id": "5pbQovveDNry",
  "ai": "reading",
  "message": "AI is reading the note. You can fill in the form meanwhile; what you type is kept.",
  "seconds": 0.0,
  "limit_s": 20,
  "fields": null,
  "not_filled": {},
  "staff_must_choose": [
    "priority",
    "receiving_hospital"
  ],
  "staff_must_confirm": true,
  "model": null
}
```

Send (as `sender`):

```json
{
  "text": "65 yr male, chest pain since 2 hours, needs cath lab and ICU bed. Send ALS ambulance. Contact Dr Mehta, casualty desk.",
  "typed": []
}
```

Comes back (200):

```json
{
  "id": null,
  "ai": "off",
  "message": "AI is off. Fill in the form by hand.",
  "seconds": 0.0,
  "limit_s": 20,
  "fields": null,
  "not_filled": {},
  "staff_must_choose": [
    "priority",
    "receiving_hospital"
  ],
  "staff_must_confirm": true,
  "model": null
}
```

Errors:

- 422: empty, over 600 characters, or an unknown name in `typed`
- 429: more than 10 notes in a minute, both ways of reading together

## GET /api/referrals/note-readings/{reading_id}

**Who:** sending_hospital

How far the reading is. Send every field that staff have touched, each time: `?typed=reason&typed=needs`. `reading`: show "AI is reading" and `seconds`. `ready`: `fields` holds only fields that nobody has touched; `not_filled` holds what the AI found for the others. **Never fill in `not_filled`**: show it beside the field, because it may name a ventilator that the person missed. `off`: the AI failed or took too long, go on by hand. One reading stops after 20 seconds (`limit_s`), but it may first wait as long for another user's note; after 45 seconds the answer is always `off`. Kept in memory for 2 minutes, only for the user who started it. When `needs` is typed, `other_need` counts as typed too.

Comes back (200):

```json
{
  "id": "5pbQovveDNry",
  "ai": "reading",
  "message": "AI is reading the note. You can fill in the form meanwhile; what you type is kept.",
  "seconds": 1.0,
  "limit_s": 20,
  "fields": null,
  "not_filled": {},
  "staff_must_choose": [
    "priority",
    "receiving_hospital"
  ],
  "staff_must_confirm": true,
  "model": null
}
```

Comes back (200):

```json
{
  "id": "5pbQovveDNry",
  "ai": "ready",
  "message": "Filled by AI. Check every field before you send. What you typed was kept.",
  "seconds": 9.1,
  "limit_s": 20,
  "fields": {
    "reason": {
      "value": "chest pain since 2 hours",
      "known": true,
      "filled_by": "ai",
      "check": "sure",
      "why": null
    },
    "needs": {
      "value": [
        "icu_bed",
        "cath_lab"
      ],
      "known": true,
      "filled_by": "ai",
      "check": "please_check",
      "why": "medical"
    },
    "other_need": {
      "value": "unknown",
      "known": false,
      "filled_by": "ai",
      "check": "please_check",
      "why": "medical"
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 404: no such reading, older than 2 minutes, or the server was started again: go on by hand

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
      "unknown": [],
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
        "arrive_at": "2026-12-28T08:46:17.648442+00:00",
        "calculated_at": "2026-12-28T08:28:02.789460+00:00",
        "method": "road_map",
        "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
        "speed_sources": {
          "road_type_median": 1.0
        },
        "live_bus_age_min": null,
        "bus_data_until": "2026-12-23T16:00:00+00:00",
        "bus_data_age_h": 112.5
      }
    },
    {
      "id": "demo-south",
      "name": "Demo South Hospital (fictional)",
      "lat": 28.5355,
      "lon": 77.209,
      "matches": true,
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
  "request_id": "example-1798446482968340500"
}
```

Comes back (201):

```json
{
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:02.981606+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:02.981606+00:00",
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

Example of an error (422), after sending `{"priority": "critical", "reason": "Heart attack, needs angiography", "needs": ["icu_bed", "cath_lab", "oxygen"], "age_group": "senior", "ambulance_type": "adva` as `sender`:

```json
{
  "detail": "a member of staff must check the form before it is sent (staff_confirmed)"
}
```

Example of an error (403), after sending `{"priority": "critical", "reason": "Heart attack, needs angiography", "needs": ["icu_bed", "cath_lab", "oxygen"], "age_group": "senior", "ambulance_type": "adva` as `driver`:

```json
{
  "detail": "only for: sending_hospital"
}
```

## GET /api/cases

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

Your cases, newest first: every running case, and the newest 200 finished ones. `?status=open`, `closed` or `cancelled`.

Comes back (200):

```json
{
  "cases": [
    {
      "id": "HV_huERwwehw",
      "status": "closed",
      "hospital_answer": {
        "state": "accepted_with_limits",
        "asked_at": "2026-12-28T08:28:07.351482+00:00",
        "answered_at": "2026-12-28T08:28:07.668357+00:00",
        "reason": null,
        "limits": "SIMULATED: ICU bed free in 30 minutes",
        "cannot_provide": [],
        "reminders": 0,
        "reminded_at": null
      },
      "patient_code": "P-SKTH6",
      "simulated": true,
      "created_at": "2026-12-28T08:28:02.981606+00:00",
      "updated_at": "2026-12-28T08:28:37.097484+00:00",
      "closed_at": "2026-12-28T08:28:37.097484+00:00",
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:02.981606+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:02.981606+00:00",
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

Example of an error (403), after sending this as `authority`:

```json
{
  "detail": "only for: sending_hospital, ambulance_service, driver, receiving_hospital"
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
  "id": "HV_huERwwehw",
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

Example of an error (422), after sending `{"answer": "declined"}` as `receiver`:

```json
{
  "detail": "say why the patient cannot be taken"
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:07.351482+00:00",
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

Cancel the transfer, with a reason. The ambulance is free again. Also possible after the hospital said that the patient has not arrived, to end that case by hand.

Send (as `sender2`):

```json
{
  "reason": "SIMULATED: sent by mistake"
}
```

Comes back (200):

```json
{
  "id": "Sa4GCtwjfZ73",
  "status": "cancelled",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:06.990713+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-BGNPP",
  "simulated": true,
  "created_at": "2026-12-28T08:28:06.990713+00:00",
  "updated_at": "2026-12-28T08:28:07.008451+00:00",
  "closed_at": "2026-12-28T08:28:07.008451+00:00",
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

- 409: already closed or cancelled, handed over, or the hospital has confirmed the patient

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

Free ambulances for this case: right type first, then nearest. `warnings` says what does not fit. Of more than 3 of one type, those farther away have a rougher estimate (`method`: `straight_line`).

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
        "arrive_at": "2026-12-28T08:37:46.837528+00:00",
        "calculated_at": "2026-12-28T08:28:06.769836+00:00",
        "method": "road_map",
        "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
        "speed_sources": {
          "road_type_median": 1.0
        },
        "live_bus_age_min": null,
        "bus_data_until": "2026-12-23T16:00:00+00:00",
        "bus_data_age_h": 112.5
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

Give the job to an ambulance. To replace one, call it again with another `ambulance_id` and a `reason`: the steps start again for the new driver. **Basic ambulance for an advanced case** (`right_type: false`): allowed, but ask the user to confirm with a short reason and send it as `basic_reason`. Both hospitals are told which equipment is missing.

Send (as `dispatcher`):

```json
{
  "ambulance_id": "AMB-01"
}
```

Comes back (200):

```json
{
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:02.981606+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 1,
    "reminded_at": "2026-12-28T08:28:06.430088+00:00"
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:06.880764+00:00",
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
  ... (shortened; the whole answer is in examples/)
```

Send (as `dispatcher`):

```json
{
  "ambulance_id": "AMB-02",
  "basic_reason": "SIMULATED: no advanced ambulance is near"
}
```

Comes back (200):

```json
{
  "id": "Kru5M6vcItav",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:02.708333+00:00",
    "answered_at": null,
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-BGKAC",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.708333+00:00",
  "updated_at": "2026-12-28T08:28:02.727618+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "critical",
  "needs": [
    "icu_bed",
    "ventilator"
  ],
  "other_need": null,
  "ambulance_type": "advanced",
  "sending_hospital": {
    "id": "demo-north",
    "name": "Demo North Clinic (fictional)",
    "lat": 28.5995,
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: that ambulance already has a job. Load the list again
- 422: replacing without a `reason`
- 422 with `detail.needs_field` = `basic_reason`: confirm the basic ambulance with a reason and send again

Example of an error (409), after sending `{"ambulance_id": "AMB-01"}` as `dispatcher`:

```json
{
  "detail": "that ambulance already has a job"
}
```

Example of an error (422), after sending `{"ambulance_id": "AMB-02"}` as `dispatcher`:

```json
{
  "detail": {
    "message": "advanced life support was asked for and this is a basic ambulance: confirm with a short reason (basic_reason)",
    "needs_field": "basic_reason",
    "missing_equipment": [
      "monitor",
      "ventilator"
    ]
  }
}
```

Example of an error (422), after sending `{"ambulance_id": "AMB-02", "basic_reason": "Patient name is written here"}` as `dispatcher`:

```json
{
  "detail": "basic_reason seems to contain a patient's name. Remove it: use only the patient code"
}
```

## POST /api/cases/{case_id}/help/seen

**Who:** ambulance_service

Tell the driver that the call for help was seen.

Comes back (200):

```json
{
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:08.235577+00:00",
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

## POST /api/cases/{case_id}/free-ambulance

**Who:** ambulance_service

The hospital has confirmed the patient, but the driver has not tapped "Handover done". 10 minutes after the hospital's tap (`driver_late_s` in `/api/options`) the ambulance service may free the ambulance, with a short reason. Call the crew first: the server never frees it by itself, because they may still be busy. It closes the case. Who did it and why is saved in `release`. A second tap is safe.

Send (as `dispatcher`):

```json
{
  "reason": "SIMULATED: crew called, they are done"
}
```

Comes back (200):

```json
{
  "id": "SXjdRi_mqXPk",
  "status": "closed",
  "hospital_answer": {
    "state": "accepted",
    "asked_at": "2026-12-28T08:28:24.883469+00:00",
    "answered_at": "2026-12-28T08:28:24.892817+00:00",
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-KMTPJ",
  "simulated": true,
  "created_at": "2026-12-28T08:28:24.883469+00:00",
  "updated_at": "2026-12-28T08:28:31.707759+00:00",
  "closed_at": "2026-12-28T08:28:31.707759+00:00",
  "cancel_reason": null,
  "priority": "urgent",
  "needs": [
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "basic",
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
      "stretcher",
      "oxygen",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: the hospital has not confirmed, the 10 minutes are not over, or the driver has tapped
- 422: no reason, or it seems to hold a phone number, name, address or ID

Example of an error (409), after sending `{"reason": "SIMULATED: too early"}` as `dispatcher`:

```json
{
  "detail": "not yet: the hospital must have confirmed the patient, and the driver must have had time to tap Handover done"
}
```

## POST /api/cases/{case_id}/steps

**Who:** driver

The driver's main button. Send `next_step` from the case. Order: accepted, started, reached_patient, patient_on_board, on_the_way, reached_hospital, handover_done. A second tap is safe: it gives `"repeated": true`. After `handover_done` the trip is over: the ambulance is free, the location track is deleted, and the case is `waiting_for_confirmation` until the hospital taps "Patient received".

Send (as `driver`):

```json
{
  "step": "accepted"
}
```

Comes back (200):

```json
{
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "waiting",
    "asked_at": "2026-12-28T08:28:02.981606+00:00",
    "answered_at": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 1,
    "reminded_at": "2026-12-28T08:28:06.430088+00:00"
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:07.021836+00:00",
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:07.678847+00:00",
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:08.024966+00:00",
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

Where the ambulance is. Send it every 3 to 5 seconds between "accepted" and "reached_hospital". **Always send `age_s`**, the seconds since the phone measured it: `(Date.now() - position.timestamp) / 1000`. Without it an old position would be shown as new. `seq` must rise for the whole trip, also after the page is loaded again: use `position.timestamp`, never a counter that starts at 1. `ignored` in the answer says that this position was not used: `older` than the last one, or a `jump` that no vehicle can make (believed as soon as a second one agrees). Nothing to do then. After a time without a connection send only the newest position.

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
  "case_id": "HV_huERwwehw",
  "position": {
    "lat": 28.593,
    "lon": 77.23,
    "at": "2026-12-28T08:28:08.016254+00:00",
    "age_s": 0,
    "stale": false,
    "simulated": false,
    "accuracy_m": null,
    "speed_kmh": null,
    "heading": null,
    "received_at": "2026-12-28T08:28:08.016254+00:00"
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
    "minutes": 9.7,
    "minutes_low": 7.5,
    "minutes_high": 13.0,
    "distance_m": 3249,
    "arrive_at": "2026-12-28T08:37:46.837528+00:00",
    "calculated_at": "2026-12-28T08:28:06.769836+00:00",
    "method": "road_map",
    "how": "Shortest time on our own road map, using 100% road type median speeds. No live traffic from Google.",
    "speed_sources": {
      "road_type_median": 1.0
    },
    "live_bus_age_min": null,
    "bus_data_until": "2026-12-23T16:00:00+00:00",
    "bus_data_age_h": 112.5,
    "to": "pickup",
    "live_position": true
  },
  "ignored": null
}
```

Errors:

- 409: before accepting or after arriving
- 422: far outside the city

Example of an error (409), after sending `{"lat": 28.57, "lon": 77.24}` as `driver`:

```json
{
  "detail": "this case is waiting for the hospital to confirm"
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:09.919851+00:00",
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
  "id": "HV_huERwwehw",
  "status": "open",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:10.164959+00:00",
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

## POST /api/cases/{case_id}/received

**Who:** receiving_hospital

The hospital's tap: "Patient received". Send no body. It closes the case. It also works a little early, once the driver has tapped "Reached hospital"; the location track is deleted at once, and the case closes at the driver's tap (or see `free-ambulance`). After the case closed by itself, it still works: the case stays `closed_unconfirmed`, and `confirmation.state` becomes `confirmed_late`.

Comes back (200):

```json
{
  "id": "HV_huERwwehw",
  "status": "closed",
  "hospital_answer": {
    "state": "accepted_with_limits",
    "asked_at": "2026-12-28T08:28:07.351482+00:00",
    "answered_at": "2026-12-28T08:28:07.668357+00:00",
    "reason": null,
    "limits": "SIMULATED: ICU bed free in 30 minutes",
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-SKTH6",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.981606+00:00",
  "updated_at": "2026-12-28T08:28:37.097484+00:00",
  "closed_at": "2026-12-28T08:28:37.097484+00:00",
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

- 409: the ambulance has not reached the hospital, or the case was cancelled

Example of an error (409), after sending this as `receiver2`:

```json
{
  "detail": "the ambulance has not reached the hospital yet"
}
```

## POST /api/cases/{case_id}/not-arrived

**Who:** receiving_hospital

The hospital says that the patient is not there, though the driver tapped "Handover done". The case stays open (or opens again), and the ambulance service and the sending hospital are alerted at once. It then waits until the hospital taps "Patient received" or the sender cancels it. `note` is optional: `{}` is enough.

Send (as `receiver`):

```json
{
  "note": "SIMULATED: nobody at the gate"
}
```

Comes back (200):

```json
{
  "id": "gyf2dmNrnujl",
  "status": "waiting_for_confirmation",
  "hospital_answer": {
    "state": "accepted",
    "asked_at": "2026-12-28T08:28:02.879403+00:00",
    "answered_at": "2026-12-28T08:28:02.889351+00:00",
    "reason": null,
    "limits": null,
    "cannot_provide": [],
    "reminders": 0,
    "reminded_at": null
  },
  "patient_code": "P-RVM4T",
  "simulated": true,
  "created_at": "2026-12-28T08:28:02.878366+00:00",
  "updated_at": "2026-12-28T08:28:03.159522+00:00",
  "closed_at": null,
  "cancel_reason": null,
  "priority": "urgent",
  "needs": [
    "oxygen"
  ],
  "other_need": null,
  "ambulance_type": "basic",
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
    "priority": "urgent",
    "reason": "SIMULATED leg fracture",
    "needs": [
      "oxygen"
    ],
    "other_need": null,
    "age_group": "adult",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: no handover was reported, or the hospital has already confirmed

Example of an error (409), after sending this as `receiver2`:

```json
{
  "detail": "the hospital has already confirmed the patient"
}
```

## GET /api/cases/{case_id}/timeline

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital

Every saved step, the minutes of each part, and the slowest part. `handover` holds both taps: show both times. The patient transfer (`total_minutes`) ends at the first of the two; the wait for the other tap is shown apart, as `hospital_confirms` or `driver_finishes`. Never show "time saved": we have no real numbers from before.

Comes back (200):

```json
{
  "case_id": "HV_huERwwehw",
  "patient_code": "P-SKTH6",
  "simulated": true,
  "steps": [
    {
      "step": "referral_sent",
      "at": "2026-12-28T08:28:02.981606+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_asked",
      "at": "2026-12-28T08:28:02.981606+00:00",
      "attempt": 1
    },
    {
      "step": "ambulance_assigned",
      "at": "2026-12-28T08:28:06.880764+00:00",
      "attempt": 1
    },
    {
      "step": "accepted",
      "at": "2026-12-28T08:28:07.021836+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_declined",
      "at": "2026-12-28T08:28:07.034884+00:00",
      "attempt": 1
    },
    {
      "step": "hospital_asked",
      "at": "2026-12-28T08:28:07.351482+00:00",
      "attempt": 2
    },
    {
      "step": "hospital_accepted",
      "at": "2026-12-28T08:28:07.668357+00:00",
      "attempt": 2
    },
    {
      "step": "started",
      "at": "2026-12-28T08:28:07.992776+00:00",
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
      "at": "2026-12-28T08:28:02.981606+00:00",
      "actor": "sender",
      "role": "sending_hospital",
      "action": "referral_sent",
      "reason": ""
    },
    {
      "at": "2026-12-28T08:28:06.430088+00:00",
      "actor": "system",
      "role": "system",
      "action": "hospital_reminded",
      "reason": ""
    },
    {
      "at": "2026-12-28T08:28:06.880764+00:00",
      "actor": "dispatcher",
      "role": "ambulance_service",
      "action": "ambulance_assigned",
      "reason": "AMB-01"
    },
    {
      "at": "2026-12-28T08:28:07.021836+00:00",
      "actor": "driver",
      "role": "driver",
      "action": "accepted",
      "reason": ""
    },
    {
      "at": "2026-12-28T08:28:07.034884+00:00",
      "actor": "receiver",
      "role": "receiving_hospital",
      "action": "hospital_declined",
      "reason": "SIMULATED: cath lab is being repaired"
    },
    {
      "at": "2026-12-28T08:28:07.351482+00:00",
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
      "driver_accepts": 0.0,
      "getting_ready_to_go": 0.02,
      "driving_to_patient": 0.0,
      "loading_patient": 0.0,
      "leaving": 0.01,
      "travel_to_hospital": 0.47,
      "handover": 0.0,
      "hospital_confirms": 0.0,
      "total": 0.57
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
      "id": "A-7C_tIaX9mxo",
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
      "informed_at": "2026-12-28T08:28:08.325627+00:00",
      "acknowledged_at": null,
      "clearing_at": null,
      "ended_at": null,
      "public_approval": {
        "state": "not_approved",
        "approved_at": null,
        "approved_by": null
      },
      "public": [],
      "simulated": true,
      "position": {
        "lat": 28.593,
        "lon": 77.23,
        "at": "2026-12-28T08:28:08.016254+00:00",
        "age_s": 1,
        "stale": false,
        "simulated": false,
        "accuracy_m": null,
        "speed_kmh": null,
        "heading": null,
        "received_at": "2026-12-28T08:28:08.016254+00:00"
      },
  ... (shortened; the whole answer is in examples/)
```

## GET /api/alerts/{alert_id}

**Who:** authority

One emergency, with the ambulance's position and arrival estimate.

Comes back (200):

```json
{
  "id": "A-7C_tIaX9mxo",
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
  "informed_at": "2026-12-28T08:28:08.325627+00:00",
  "acknowledged_at": null,
  "clearing_at": null,
  "ended_at": null,
  "public_approval": {
    "state": "not_approved",
    "approved_at": null,
    "approved_by": null
  },
  "public": [],
  "simulated": true,
  "position": {
    "lat": 28.593,
    "lon": 77.23,
    "at": "2026-12-28T08:28:08.016254+00:00",
    "age_s": 1,
    "stale": false,
    "simulated": false,
    "accuracy_m": null,
    "speed_kmh": null,
    "heading": null,
    "received_at": "2026-12-28T08:28:08.016254+00:00"
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 404: no such alert

## POST /api/alerts/{alert_id}/action

**Who:** authority

`acknowledge`; `clearing` ("we are clearing the way"); `approve_public`; `pause_public`; `resume_public`; `stop_public`. **One approval covers the whole trip.** The server then warns one small area ahead of the ambulance's real position and moves the same alert on as it drives. It waits while the ambulance stands still or its direction is unclear, and never warns the same place twice in one trip, so after approving or resuming it can take a while until an area starts. `public_approval.state` is `not_approved`, `approved`, `paused`, `stopped`, or `needs_approval`: the destination changed, so ask again. `public` lists the alerts, the newest last; at most one is `active`, and there may be none for a while. Its `text` is what the phone preview shows and speaks. **Always label it SIMULATED.**

Send (as `authority`):

```json
{
  "action": "acknowledge"
}
```

Comes back (200):

```json
{
  "id": "A-7C_tIaX9mxo",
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
  "informed_at": "2026-12-28T08:28:08.325627+00:00",
  "acknowledged_at": "2026-12-28T08:28:08.644980+00:00",
  "clearing_at": null,
  "ended_at": null,
  "public_approval": {
    "state": "not_approved",
    "approved_at": null,
    "approved_by": null
  },
  "public": [],
  "simulated": true,
  "position": {
    "lat": 28.593,
    "lon": 77.23,
    "at": "2026-12-28T08:28:08.016254+00:00",
    "age_s": 1,
    "stale": false,
    "simulated": false,
    "accuracy_m": null,
    "speed_kmh": null,
    "heading": null,
    "received_at": "2026-12-28T08:28:08.016254+00:00"
  },
  "eta": {
    "label": "estimate, not validated for ambulances",
  ... (shortened; the whole answer is in examples/)
```

Errors:

- 409: nothing is approved to pause or stop, a new destination is still being chosen, or the emergency is over

Example of an error (409), after sending `{"action": "pause_public"}` as `authority`:

```json
{
  "detail": "the public alerts are not approved, so none is running"
}
```

## GET /api/events

**Who:** sending_hospital, ambulance_service, driver, receiving_hospital, authority

Events you missed, oldest first, at most 200: ask again with the last `id` until the list is empty. `after` is the last `id` you have. Moves of a public alert (`public_alert_moved`) are deleted when its emergency ends.

Comes back (200):

```json
{
  "events": [
    {
      "id": 4,
      "type": "job_assigned",
      "at": "2026-12-28T08:28:06.880764+00:00",
      "urgent": true,
      "text": {
        "en": "New job. Pick up from Demo North Clinic (fictional).",
        "hi": "नया काम। Demo North Clinic (fictional) से मरीज़ को लें।"
      },
      "data": {
        "priority": "critical"
      },
      "simulated": true,
      "case_id": "HV_huERwwehw"
    },
    {
      "id": 8,
      "type": "step_done",
      "at": "2026-12-28T08:28:07.021836+00:00",
      "urgent": false,
      "text": {
        "en": "The driver accepted the job.",
        "hi": "चालक ने काम स्वीकार किया।"
      },
      "data": {
        "step": "accepted"
      },
      "simulated": true,
      "case_id": "HV_huERwwehw"
    },
    {
      "id": 9,
      "type": "hospital_declined",
      "at": "2026-12-28T08:28:07.034884+00:00",
      "urgent": true,
      "text": {
        "en": "Demo South Hospital (fictional) cannot take the patient. Another hospital is being chosen.",
        "hi": "Demo South Hospital (fictional) मरीज़ को नहीं ले सकता। दूसरा अस्पताल चुना जा रहा है।"
      },
      "data": {},
      "simulated": true,
      "case_id": "HV_huERwwehw"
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
  "speed": 6,
  "auto_steps": false
}
```

Comes back (200):

```json
{
  "case_id": "HV_huERwwehw",
  "running": true,
  "speed": 6.0,
  "auto_steps": false,
  "simulated": true
}
```

Errors:

- 403: demo mode is off
- 409: no ambulance assigned
